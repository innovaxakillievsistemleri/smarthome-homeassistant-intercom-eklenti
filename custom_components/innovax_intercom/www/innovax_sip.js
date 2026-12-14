// Innovax SmartHome Intercom: connects the sip_core panel (window.sipCore, JsSIP) to Asterisk through
// the integration's own SIP bridge (/api/innovax_intercom/sip_ws). Loaded on every page by the integration
// (frontend.add_extra_js_url); does nothing when sip_core is not installed.
//
// Why: sip_core reaches Asterisk through Supervisor ingress (admins only) or an HA signed path whose secret
// changes on every HA start. After a restart or an update the panel kept reconnecting with the old address
// and the doorbell stopped ringing until the page was reloaded. The bridge token is per user and does not
// change on restart, so JsSIP's own reconnect works. If the socket stays down for a minute anyway
// (for example after the key was rotated), a new address is fetched and the UA is restarted.
(function () {
  if (window.__innovaxSip) return;
  window.__innovaxSip = true;

  const TAG = "Innovax SIP:";
  const BRIDGE_PATH = "/api/innovax_intercom/sip_ws";
  const WATCH_MS = 15000;
  const DOWN_LIMIT = 4; // 4 x 15 s = 1 min disconnected -> new address

  function getHass() {
    const ha = document.querySelector("home-assistant");
    return ha && ha.hass;
  }

  async function bridgeUrl() {
    const hass = getHass();
    if (!hass) throw new Error("hass not ready");
    const r = await hass.callWS({ type: "innovax_intercom/sip_ws_url" });
    return (location.protocol === "https:" ? "wss" : "ws") + "://" + location.host + r.path;
  }

  let busy = false;
  async function attach(s, reason) {
    if (busy) return;
    busy = true;
    try {
      const url = await bridgeUrl();
      s.fetchWSSUrl = bridgeUrl; // sip_core's own config reload uses the bridge too
      if (s.wssUrl === url && s.ua && s.ua.isConnected()) return;
      console.info(TAG, "connecting through the bridge (" + reason + ")");
      s.wssUrl = url;
      const fresh = !s.ua; // sip_core init stopped before it created the UA
      if (!s.config) s.config = await s.fetchConfig(s.hass || getHass());
      if (s.ua) {
        try { s.ua.stop(); } catch (e) { /* already stopped */ }
      }
      if (fresh) {
        if (!s.incomingAudio && s.setupAudio) {
          await s.setupAudio().catch(function (e) { console.warn(TAG, "audio setup", e); });
        }
        await s.setupUser(); // creates the UA with s.wssUrl
        s.ua.start();
        if (s.setupVisibilityRecovery) s.setupVisibilityRecovery();
        if (s.config.popup_config !== null && s.setupPopup) s.setupPopup();
      } else {
        s.ua = s.setupUA();
        s.ua.start();
      }
      if (s.triggerUpdate) s.triggerUpdate();
    } catch (e) {
      console.warn(TAG, "attach failed (" + reason + ")", e);
    } finally {
      busy = false;
    }
  }

  let down = 0;
  function watch() {
    const s = window.sipCore;
    if (!s) return;
    const onBridge = typeof s.wssUrl === "string" && s.wssUrl.indexOf(BRIDGE_PATH) >= 0;
    if (!onBridge || !s.ua) {
      down = 0;
      attach(s, onBridge ? "no UA" : "start");
      return;
    }
    if (s.ua.isConnected()) {
      down = 0;
      return;
    }
    if (++down >= DOWN_LIMIT && s.callState === "idle") {
      down = 0;
      attach(s, "socket down");
    }
  }

  // sip_core's call screens have English titles built into the code ("Incoming call from X" ...).
  // Translate them after every render (lit leaves an unchanged text node alone, so the translation stays).
  function isTurkish(el) {
    const h = (el && el.hass) || getHass();
    return ((h && (h.locale && h.locale.language || h.language)) || navigator.language || "").slice(0, 2) === "tr";
  }
  const TR = [
    [/^Incoming call from (.+)$/, "$1 arıyor"],
    [/^Outgoing call to (.+)$/, "$1 aranıyor"],
    [/^Connecting to (.+)$/, "$1 bağlanıyor"],
    [/^Connected to (.+)$/, "$1 ile görüşülüyor"],
    [/^No active call$/, "Aktif arama yok"],
  ];
  function translate(root) {
    if (!root) return;
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      const text = node.nodeValue && node.nodeValue.trim();
      if (!text) continue;
      for (const [re, to] of TR) {
        if (re.test(text)) { node.nodeValue = text.replace(re, to); break; }
      }
    }
  }
  {
    ["sip-call-dialog", "sip-call-card", "sip-call-button"].forEach(function (tag) {
      customElements.whenDefined(tag).then(function () {
        const proto = customElements.get(tag).prototype;
        if (proto.__ixTr) return;
        proto.__ixTr = true;
        const orig = proto.updated;
        proto.updated = function (changed) {
          if (orig) orig.call(this, changed);
          try { if (isTurkish(this)) translate(this.shadowRoot); } catch (e) { /* never break the call screen */ }
        };
      });
    });
  }

  // window.sipCore is set after sip_core's init finished (or failed); wait up to 2 min for it.
  let tries = 0;
  const wait = setInterval(function () {
    if (window.sipCore) {
      clearInterval(wait);
      watch();
      setInterval(watch, WATCH_MS);
    } else if (++tries > 120) {
      clearInterval(wait);
    }
  }, 1000);
})();
