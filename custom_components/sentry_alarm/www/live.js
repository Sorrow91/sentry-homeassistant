// Live-Bild einer Kamera über die eigenen Wege von Home Assistant: erst WebRTC, sonst HLS.

// Kameras aus der Cloud brauchen bis zum ersten Bild oft viele Sekunden
const GEDULD = {rtc: 20000, hls: 30000};

export class Live {
  constructor(hass, kamera) {
    this.hass = hass;
    this.kamera = kamera;
    this.video = Object.assign(document.createElement('video'), {muted: true, autoplay: true, playsInline: true});
  }

  /** Fertig, sobald ein Bild läuft. Bricht mit einem Fehler ab, wenn kein Weg klappt. Reißt es später ab, kommt der Fehler über abbruch(). */
  async starte() {
    const {frontend_stream_types: wege} = await this.ruf('capabilities');
    const geht = {rtc: wege.includes('web_rtc') && window.RTCPeerConnection, hls: wege.includes('hls') && this.video.canPlayType('application/vnd.apple.mpegurl')};
    let fehler = new Error('Diese Kamera liefert kein Live-Bild.');
    for (const weg of ['rtc', 'hls'].filter(w => geht[w])) {
      if (this.aus) return;
      try { return await this.warte(weg); } catch (e) { fehler = e; this.trenne(); }
    }
    throw fehler;
  }

  ruf(was, mehr) { return this.hass.callWS({type: 'camera/' + was, entity_id: this.kamera, ...mehr}); }

  warte(weg) {
    return new Promise((ja, nein) => {
      let laeuft = false;
      const uhr = setTimeout(() => nein(new Error('Die Kamera antwortet nicht.')), GEDULD[weg]);
      this.scheitere = e => { clearTimeout(uhr); laeuft ? this.abbruch?.(e) : nein(e); };
      // Erst fortlaufende Zeit heißt Bild. „playing“ kommt in Chrome auch kurz vor einem Fehler
      this.video.ontimeupdate = () => { if (!laeuft && this.video.currentTime > 0) { laeuft = true; clearTimeout(uhr); ja(); } };
      this.video.onerror = () => this.scheitere(new Error('Das Bild lässt sich hier nicht abspielen.'));
      this[weg]().catch(this.scheitere);
    });
  }

  async hls() {
    const {url} = await this.ruf('stream', {format: 'hls'});
    if (this.aus) return;
    this.video.src = this.hass.hassUrl(url);
    this.video.play().catch(() => {});
  }

  async rtc() {
    const k = await this.ruf('webrtc/get_client_config');
    if (this.aus) return;
    const pc = this.pc = new RTCPeerConnection(k.configuration), strom = new MediaStream(), offen = [];
    let sitzung;
    if (k.dataChannel) pc.createDataChannel(k.dataChannel);
    for (const art of ['audio', 'video']) pc.addTransceiver(art, {direction: 'recvonly'});
    const schicke = c => this.ruf('webrtc/candidate', {session_id: sitzung, candidate: c}).catch(() => {});
    pc.onicecandidate = e => { if (e.candidate?.candidate) sitzung ? schicke(e.candidate.toJSON()) : offen.push(e.candidate.toJSON()); };
    pc.ontrack = e => { strom.addTrack(e.track); this.video.srcObject = strom; this.video.play().catch(() => {}); };
    pc.onconnectionstatechange = () => { if (pc.connectionState === 'failed') this.scheitere(new Error('Die Kamera ist nicht erreichbar.')); };
    await pc.setLocalDescription(await pc.createOffer());
    if (pc !== this.pc) return;
    this.ab = this.hass.connection.subscribeMessage(async m => {
      if (pc !== this.pc) return;
      try {
        if (m.type === 'session') { sitzung = m.session_id; offen.splice(0).forEach(schicke); }
        else if (m.type === 'answer') await pc.setRemoteDescription({type: 'answer', sdp: m.answer});
        else if (m.type === 'candidate') await pc.addIceCandidate(typeof m.candidate === 'string' ? {candidate: m.candidate, sdpMid: '0'} : m.candidate);
        else if (m.type === 'error') this.scheitere(new Error(m.message));
      } catch (e) { this.scheitere(e); }
    }, {type: 'camera/webrtc/offer', entity_id: this.kamera, offer: pc.localDescription.sdp});
    await this.ab;
  }

  trenne() {
    this.ab?.then(f => f()).catch(() => {});
    this.pc?.close();
    this.ab = this.pc = null;
    const v = this.video;
    v.ontimeupdate = v.onerror = null;
    v.pause();
    v.srcObject = null;
    v.removeAttribute('src');
    v.load();
  }

  ende() {
    this.aus = true;
    this.trenne();
  }
}
