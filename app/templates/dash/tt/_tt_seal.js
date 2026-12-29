{% raw %}
  // ── SEALING THE PASSWORD (v5.306) — docs/TRADING_TERMINAL_CONTRACT.md, section 1 ─────────────────────────────
  // The broker password is locked HERE, in the browser, to the public key of the execution service (the bridge).
  // What leaves this page is the locked form only. The platform stores it and cannot open it: the key that opens
  // it exists on the bridge alone. Nothing in this file writes the password anywhere — not to localStorage, not to
  // sessionStorage, not to a URL, not to the console — and nothing here keeps it after the promise settles.
  //
  //   e        = an ephemeral ECDH P-256 key pair, made for this one seal
  //   shared   = ECDH(e.private, bridge.public)                                   32 bytes
  //   key      = HKDF-SHA256(ikm = shared, salt = e.public_raw(65) || bridge.public_raw(65),
  //                          info = "signalmesh-tt-seal-v1")                      32 bytes
  //   nonce    = 12 random bytes
  //   plain    = UTF-8 JSON {"login":"<login>","server":"<server>","password":"<password>"}
  //   AAD      = UTF-8 "tt1|<login>|<server>"
  //   ct       = AES-256-GCM(key, nonce, plain, AAD), the 16-byte tag appended
  //   sealed   = "tt1." + b64(e.public_raw) + "." + b64(nonce) + "." + b64(ct)    (standard base64)
  var ttSeal = (function () {
    var INFO = 'signalmesh-tt-seal-v1';
    var CANNOT = 'This browser cannot lock the password (needs HTTPS). Nothing was sent.';

    function available() {
      return !!(window.isSecureContext && window.crypto && window.crypto.subtle && window.crypto.getRandomValues);
    }
    function b64(bytes) {
      var s = '', i;
      for (i = 0; i < bytes.length; i++) s += String.fromCharCode(bytes[i]);
      return btoa(s);
    }
    function unb64(text) {
      var s = atob(String(text || '').replace(/\s+/g, '')), out = new Uint8Array(s.length), i;
      for (i = 0; i < s.length; i++) out[i] = s.charCodeAt(i);
      return out;
    }
    function hex(bytes) {
      var s = '', i;
      for (i = 0; i < bytes.length; i++) s += (bytes[i] < 16 ? '0' : '') + bytes[i].toString(16);
      return s;
    }
    function utf8(text) { return new TextEncoder().encode(text); }
    function wipe(bytes) { for (var i = 0; i < bytes.length; i++) bytes[i] = 0; }   // the plain bytes this file made
    function bridgeRaw(publicKeyB64) {
      var raw;
      try { raw = unb64(publicKeyB64); } catch (e) { raw = null; }
      if (!raw || raw.length !== 65 || raw[0] !== 4)
        throw new Error('The key of the execution service is not a P-256 public key. Nothing was sent.');
      return raw;
    }

    // The fingerprint of a bridge key as this browser computes it: lowercase hex SHA-256 of the 65 raw bytes.
    function fingerprint(publicKeyB64) {
      if (!available()) return Promise.reject(new Error(CANNOT));
      var raw;
      try { raw = bridgeRaw(publicKeyB64); } catch (e) { return Promise.reject(e); }
      return crypto.subtle.digest('SHA-256', raw).then(function (d) { return hex(new Uint8Array(d)); });
    }

    // seal(publicKeyB64, login, server, password) -> Promise<"tt1.<e>.<nonce>.<ct>">
    function seal(publicKeyB64, login, server, password) {
      if (!available()) return Promise.reject(new Error(CANNOT));
      var subtle = crypto.subtle, raw, ePubRaw;
      try { raw = bridgeRaw(publicKeyB64); } catch (e) { return Promise.reject(e); }
      login = String(login); server = String(server); password = String(password);
      var plain = utf8(JSON.stringify({login: login, server: server, password: password}));
      var aad = utf8('tt1|' + login + '|' + server);
      var nonce = crypto.getRandomValues(new Uint8Array(12));
      var curve = {name: 'ECDH', namedCurve: 'P-256'};
      return Promise.all([
        subtle.importKey('raw', raw, curve, false, []),
        subtle.generateKey(curve, false, ['deriveBits'])          // the private half can never be exported
      ]).then(function (k) {
        return Promise.all([
          subtle.exportKey('raw', k[1].publicKey),
          subtle.deriveBits({name: 'ECDH', public: k[0]}, k[1].privateKey, 256)
        ]);
      }).then(function (r) {
        ePubRaw = new Uint8Array(r[0]);
        var salt = new Uint8Array(ePubRaw.length + raw.length);
        salt.set(ePubRaw, 0); salt.set(raw, ePubRaw.length);
        return subtle.importKey('raw', r[1], 'HKDF', false, ['deriveKey']).then(function (ikm) {
          return subtle.deriveKey({name: 'HKDF', hash: 'SHA-256', salt: salt, info: utf8(INFO)}, ikm,
                                  {name: 'AES-GCM', length: 256}, false, ['encrypt']);
        });
      }).then(function (key) {
        return subtle.encrypt({name: 'AES-GCM', iv: nonce, additionalData: aad, tagLength: 128}, key, plain);
      }).then(function (ct) {
        wipe(plain);
        return 'tt1.' + b64(ePubRaw) + '.' + b64(nonce) + '.' + b64(new Uint8Array(ct));
      }, function (e) {
        wipe(plain);
        throw new Error('The password could not be locked in this browser (' + ((e && e.name) || 'error') + '). Nothing was sent.');
      });
    }

    return {available: available, seal: seal, fingerprint: fingerprint, CANNOT: CANNOT};
  })();
{% endraw %}
