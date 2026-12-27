// Panel „Sentry“ in der Seitenleiste von Home Assistant

const FASSUNG = new URL(import.meta.url).search;
const {Seiten} = await import('./pages.js' + FASSUNG);
await import('./card.js' + FASSUNG);

const STIL = String.raw`*{box-sizing:border-box;min-width:0;-webkit-tap-highlight-color:transparent}
:host{color-scheme:light;--grund:#f2f2f7;--karte:#fff;--text:#111113;--leise:#66666e;--linie:rgba(60,60,67,.16);--feld:rgba(118,118,128,.14);--voll:#1c1c1e;--aufvoll:#fff;--blau:#0066d6;--rot:#d70015;--rund:14px;display:block;min-height:100vh;color:var(--text);background:var(--grund);font:400 17px/1.35 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Inter,sans-serif}
:host([dunkel]){color-scheme:dark;--grund:#000;--karte:#1c1c1e;--text:#f5f5f7;--leise:#9a9aa2;--linie:rgba(235,235,245,.14);--feld:rgba(118,118,128,.28);--voll:#f5f5f7;--aufvoll:#111113;--blau:#409cff;--rot:#ff5a4f}
[hidden]{display:none!important}
h1{font-size:32px;line-height:1.15;letter-spacing:-.02em;font-weight:700;margin:12px 4px 20px;outline:0;overflow-wrap:break-word}
h2{font-size:15px;font-weight:600;color:var(--leise);margin:0 16px 8px}
p{margin:0 0 14px}
button,select,input{font:inherit;color:inherit;border:0;background:none}
button{cursor:pointer;touch-action:manipulation}
button:focus-visible,select:focus-visible,a:focus-visible,input:focus-visible{outline:3px solid var(--blau);outline-offset:-2px}
.gruppe{margin:0 0 28px}
.karte{background:var(--karte);border-radius:var(--rund);overflow:hidden}
.fuss{font-size:14px;line-height:1.4;color:var(--leise);margin:8px 16px 0}
.zeile{position:relative;display:flex;align-items:center;gap:12px;width:100%;min-height:52px;padding:8px 16px;text-align:left;color:inherit;text-decoration:none}
.zeile+.zeile::before{content:"";position:absolute;left:16px;right:0;top:0;border-top:1px solid var(--linie)}
.zeile>:first-child{flex:1}
.zeile>:first-child:not(.ic),.ic+span{min-width:min-content}
.zeile output{color:var(--leise);text-align:right;overflow-wrap:anywhere}
.weiter output{flex:0 1 auto;max-width:60%}
.weiter:active,.aktion:active{background:var(--feld)}
.zeile>.ic{flex:none;width:24px;height:24px;fill:none;stroke:var(--leise);stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.ic+span{flex:1}
.akku{display:flex;align-items:center;gap:6px;margin-top:2px;font-size:14px;line-height:1.3;color:var(--leise);white-space:nowrap}
.akku svg{width:25px;height:12px;flex:none;fill:none;stroke:currentColor;stroke-width:1.5;stroke-linecap:round}
.akku .voll{fill:#2fb950;stroke:none}
.akku.schwach{color:var(--rot)}.akku.schwach .voll{fill:currentColor}
.akku .nur{position:absolute;clip-path:inset(50%)}
.zeile>.akku{margin:0;font-size:inherit}
.pf,.zur svg,.leer svg{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round;flex:none}
.pf{color:var(--leise);opacity:.65;margin:0 -5px 0 -6px}
.zeile.aktion{display:flex;color:var(--blau)}
.zeile.rot{color:var(--rot)}
.schalter{position:relative;width:52px;height:32px;flex:none;border-radius:16px;background:var(--feld);box-shadow:inset 0 0 0 1px var(--linie);transition:background .2s}
.schalter::before{content:"";position:absolute;inset:-8px}
.schalter::after{content:"";position:absolute;left:2px;top:2px;width:28px;height:28px;border-radius:50%;background:#fff;box-shadow:0 1px 4px rgba(0,0,0,.3);transition:transform .2s}
.schalter[aria-checked=true]{background:#2fb950;box-shadow:none}
.schalter[aria-checked=true]::after{transform:translateX(20px)}
select{-webkit-appearance:none;appearance:none;min-height:44px;margin:-4px -4px -4px 0;padding:0 22px 0 8px;border-radius:8px;flex:0 1 auto;text-overflow:ellipsis;color:var(--leise);text-align:right;text-align-last:right;background:no-repeat right 4px center/11px 16px url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 11 16' fill='none' stroke='%2388888f' stroke-width='1.8' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M2 6l3.5-3.5L9 6M2 10l3.5 3.5L9 10'/%3E%3C/svg%3E")}
select option{color:#111;background:#fff}
.wert{flex:0 1 60%;min-height:44px;margin:-4px 0;padding:0;border-radius:6px;text-align:right;text-overflow:ellipsis}
.wert::placeholder,.eingabe::placeholder{color:var(--leise);opacity:.75}
.haupt{display:flex;align-items:center;justify-content:center;width:100%;min-height:52px;border-radius:var(--rund);background:var(--voll);color:var(--aufvoll);font-weight:600;text-decoration:none;text-align:center;padding:8px 18px;margin:0 0 28px}
.haupt.still{background:var(--karte);color:var(--blau)}
.zur{display:flex;align-items:center;gap:4px;min-height:44px;margin:-8px 0 0 -6px;padding:0 12px 0 0;color:var(--blau)}
.zur svg{width:22px;height:22px}
.zur+h1{margin-top:6px}
.tag{flex:none;min-height:44px;margin:-4px 0;padding:0;color:var(--leise);text-align:right;-webkit-appearance:none;appearance:none}
.tag[type=date]{color:inherit}
.weiter:has(.ic)+.weiter:has(.ic)::before{left:52px}
.fehler{color:var(--rot);margin:-6px 4px 18px}
.sperre{margin:-8px 4px 20px}
main{max-width:520px;margin:0 auto;padding:20px max(16px,env(safe-area-inset-right)) calc(92px + env(safe-area-inset-bottom)) max(16px,env(safe-area-inset-left))}
sentry-alarm-card{margin:0 0 32px}
.fuss.gruppe{margin-bottom:24px}
.zeile.mit{padding-left:4px;gap:0}
.zeile.mit>.rund{flex:none;display:grid;place-items:center;width:44px;height:44px;margin:-4px 4px -4px 0;border-radius:50%}
.rund svg{width:22px;height:22px;fill:none;stroke:#fff;stroke-width:2.2;stroke-linecap:round}.rund circle{stroke:none}
.zeile.mit>span:last-child{flex:1}
.auf{display:flex;align-items:center;gap:12px;flex:1;align-self:stretch;min-height:44px;margin:-4px -16px -4px 0;padding:4px 16px 4px 0;text-align:left}
.auf>span{flex:1}
.auf:active{background:var(--feld)}
.weiter.blau>span{color:var(--blau)}
.kopierbar{-webkit-user-select:text;user-select:text}
.bild{display:block;width:100%;min-height:120px;background:var(--feld)}
.code{position:relative;display:flex;justify-content:center;gap:10px;margin:24px 0 20px}
.code i{flex:0 1 44px;height:54px;border-radius:12px;background:var(--karte);display:grid;place-items:center}
.code i.da::after{content:"";width:12px;height:12px;border-radius:50%;background:currentColor}
.code input{position:absolute;inset:0;width:100%;height:100%;opacity:0;font-size:17px}
.code input:focus~i.dran{box-shadow:0 0 0 2px var(--blau)}
#sperre>p:not([class]){margin:0 4px 14px}
#sperre .fuss{margin:0 16px 28px}
#sperre .mitte{text-align:center}
#sperre .fehler{text-align:center;margin:0 16px 16px}
#sperre .haupt.still{margin-top:-16px}
#oben:not([hidden])+#seite h1{position:absolute;clip-path:inset(50%)}
.menue{width:44px;height:44px;margin:-8px 0 0 -8px;display:none;place-items:center}
:host([schmal]) .menue{display:grid}
.menue svg{width:26px;height:26px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round}
nav{position:fixed;left:0;right:0;bottom:0;display:grid;grid-template-columns:repeat(5,minmax(0,120px));justify-content:center;background:var(--karte);border-top:1px solid var(--linie);padding:5px 8px calc(5px + env(safe-area-inset-bottom));z-index:3}
nav button{display:grid;justify-items:center;align-content:center;gap:2px;min-height:48px;font-size:12px;color:var(--leise);border-radius:10px}
nav svg{width:25px;height:25px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
nav [aria-current=true]{color:var(--text);font-weight:600}
:host(:not([schmal])) .ganz{display:grid;grid-template-columns:216px 1fr;min-height:100vh}
:host(:not([schmal])) nav{position:sticky;top:0;height:100vh;grid-template-columns:1fr;align-content:start;justify-content:stretch;gap:4px;padding:48px 12px;border:0;border-right:1px solid var(--linie);order:-1}
:host(:not([schmal])) nav button{display:flex;align-items:center;gap:12px;min-height:46px;padding:0 14px;font-size:16px;color:var(--text)}
:host(:not([schmal])) nav [aria-current=true]{background:var(--feld)}
:host(:not([schmal])) main{width:100%;max-width:600px;padding:40px 20px}
@media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important}}`;

const BEREICHE = [
  ['uebersicht', 'Übersicht', '<path d="M4 11l8-7 8 7v9h-5.5v-6h-5v6H4z"/>'],
  ['alarm', 'Alarm', '<path d="M12 3l7.5 3v5.5c0 4.6-3.1 7.9-7.5 9.5-4.4-1.6-7.5-4.9-7.5-9.5V6z"/>'],
  ['sensoren', 'Sensoren', '<rect x="4" y="3.5" width="6" height="17" rx="1.8"/><path d="M7 7.5v.01M13.5 9.2a4.5 4.5 0 0 1 0 5.6M16.7 6.5a8.7 8.7 0 0 1 0 11"/>'],
  ['codes', 'Codes', '<rect x="5" y="10.5" width="14" height="10" rx="2.5"/><path d="M8 10.5V7.5a4 4 0 0 1 8 0v3"/>'],
  ['geraete', 'Geräte', '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="4.5"/>'],
];

const E = t => String(t ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt() + ';');
const PFEIL = '<svg class="pf" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7"/></svg>';
const weiter = (seite, name, wert = '') => `<button type="button" class="zeile weiter" data-seite="${E(seite)}"><span>${E(name)}</span><output>${E(wert)}</output>${PFEIL}</button>`;
const gruppe = (titel, zeilen, fuss) => zeilen.length ? `<div class="gruppe">${titel ? `<h2>${E(titel)}</h2>` : ''}<div class="karte">${zeilen.join('')}</div>${fuss ? `<p class="fuss">${E(fuss)}</p>` : ''}</div>` : '';

const KREIS = {weg: ['var(--rot)', 'M7 12h10'], dazu: ['#2fb950', 'M7 12h10M12 7v10']};
const kreis = k => `<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="11" fill="${KREIS[k][0]}"/><path d="${KREIS[k][1]}"/></svg>`;
const MODI = {abwesend: 'Abwesend', zuhause: 'Zuhause', nacht: 'Nacht', urlaub: 'Urlaub'};
const GRUPPEN = [['Türen', ['tuer']], ['Fenster', ['fenster', 'sonstige']], ['Bewegung', ['bewegung']]];
const IMMER = ['rauch', 'wasser', 'gas', 'manipulation'];
const ADRESSE = {zigbee: 'Zigbee-Adresse', mac: 'MAC-Adresse', bluetooth: 'Bluetooth-Adresse', upnp: 'UPnP-Adresse'};

// Dieselben Seiten wie am Gerät. Nach jedem Zeichnen sieht das Panel nach, ob sie geschützt sind
class PanelSeiten extends Seiten {
  bilder = null;
  male() {
    super.male();
    if (!this.d) return;
    const seite = this.pfad.at(-1);
    // Sensoren haben hier einen eigenen Bereich. Beim Einrichten führt der Weg noch über „Alarm“
    if (seite === 'alarm' && Object.keys(this.d.einstellungen.sensoren).length) this.ort.querySelector('[data-seite=sensoren]')?.remove();
    if (['bild', 'bilder'].includes(seite)) this.ort.querySelector('.sperre')?.remove();
    this.gezeichnet();
  }

  // Kameras stehen hier bei den Sensoren statt unter „Bei Alarm“
  ohneKameras(seite) {
    const d = this.d, e = d.einstellungen;
    this.d = {...d, einstellungen: {...e, alarm: {...e.alarm, kameras: []}}, auswahl: {...d.auswahl, kameras: []}};
    try { return seite(); } finally { this.d = d; }
  }
  s_alarm() { return this.ohneKameras(() => super.s_alarm()); }
  s_beialarm() { return this.ohneKameras(() => super.s_beialarm()); }

  s_sensoren() {
    const [titel, inhalt] = super.s_sensoren(), da = this.d.einstellungen.alarm.kameras, frei = this.freieKameras().length;
    const kameras = gruppe('Kameras', [...da.map(n => weiter('kamera/' + n, this.kameraName(n), 'Bild bei Alarm')), ...(frei ? [weiter('kameraneu', 'Kamera hinzufügen', frei)] : [])]);
    // Vor „Sensor hinzufügen“, das steht immer zuletzt
    const i = inhalt.lastIndexOf('<div class="gruppe">');
    return [titel, inhalt.slice(0, i) + kameras + inhalt.slice(i)];
  }

  // ---- Geräte je Modus

  s_modus(m) {
    const [titel, inhalt] = super.s_modus(m), {einstellungen: e, sensoren} = this.d;
    if (!e.modi[m].an) return [titel, inhalt];
    const alle = Object.entries(e.sensoren), da = GRUPPEN.flatMap(([, arten]) => alle.filter(([, s]) => s.an && arten.includes(s.art) && s.modi.includes(m)));
    const zeilen = da.map(([n, s]) => {
      const x = sensoren[n], name = x.name + (s.art === 'bewegung' ? ' (Bewegung)' : ''), offen = x.lage === 'offen';
      return `<div class="zeile mit"><button type="button" class="rund" aria-label="${E(name)} entfernen" data-pfad="sensoren|${E(n)}|modi" data-wert="${m}">${kreis('weg')}</button>` +
        `<button type="button" class="auf" data-seite="sensor/${E(n)}"><span>${E(name)}</span><output>${x.lage === 'unklar' ? 'Nicht erreichbar' : s.art === 'bewegung' ? (offen ? 'Erkannt' : '') : offen ? 'Offen' : 'Zu'}</output>${PFEIL}</button></div>`;
    });
    const immer = alle.some(([, s]) => s.an && IMMER.includes(s.art)) ? '<p class="fuss">Rauch, Wasser, Gas und Manipulation werden immer überwacht.</p>' : '';
    return [titel, inhalt.split('<div class="gruppe"><h2>Überwacht</h2>')[0] + `<div class="gruppe"><h2>Überwacht</h2><div class="karte">${zeilen.join('')}${weiter('dazu/' + m, 'Geräte hinzufügen').replace('zeile weiter', 'zeile weiter blau')}</div>${immer}</div>`];
  }
  s_dazu(m) {
    const {einstellungen: e, sensoren, auswahl} = this.d, alle = Object.entries(e.sensoren);
    const dazu = (name, daten) => `<button type="button" class="zeile mit" ${daten}><span class="rund">${kreis('dazu')}</span><span>${E(name)}</span></button>`;
    const neu = auswahl.sensoren.filter(s => !IMMER.includes(s.art));
    return ['Geräte hinzufügen', (GRUPPEN.map(([t, arten]) => gruppe(t, alle.filter(([, s]) => s.an && arten.includes(s.art) && !s.modi.includes(m)).map(([n]) => dazu(sensoren[n].name, `data-pfad="sensoren|${E(n)}|modi" data-wert="${m}"`)))).join('') +
      gruppe('Noch nicht in Sentry', neu.map(s => dazu(s.name, `data-tu="dazu" data-wert="${E(s.id)}"`)), `Kommen auch unter „Sensoren“ dazu und werden zuerst nur bei „${MODI[m]}“ überwacht.`)) || '<p class="fuss">Keine weiteren Geräte gefunden.</p>'];
  }
  async t_dazu(id) { await this.tu('sensor_neu', {id, modus: this.pfad.at(-1).split('/')[1]}); }

  // ---- Gerät hinter einem Sensor oder einer Kamera

  s_sensor(n) {
    const seite = super.s_sensor(n);
    if (!seite) return null;
    const i = seite[1].lastIndexOf('<div class="gruppe">');
    return [seite[0], seite[1].slice(0, i) + this.geraet(n) + seite[1].slice(i)];
  }
  geraet(n) {
    const g = this.d.herkunft[n];
    if (!g) return '';
    const zeilen = [['Name', g.name], ['Bereich', g.bereich], ['Hersteller', g.hersteller], ['Modell', g.modell], ['Version', g.version], ['Hardware', g.hardware], ['Seriennummer', g.seriennummer],
      ...(g.adressen || []).map(([art, w]) => [ADRESSE[art] || 'Adresse', w]), ['Verbunden über', g.ueber], ['Entität', n]];
    return gruppe('Gerät', [...zeilen.filter(z => z[1]).map(([k, w]) => `<div class="zeile"><div>${k}</div><output class="kopierbar">${E(w)}</output></div>`),
      ...(g.geraet ? [`<button type="button" class="zeile aktion" data-tu="geraet" data-wert="${E(g.geraet)}">In Home Assistant öffnen</button>`] : [])]);
  }
  t_geraet(id) {
    history.pushState(null, '', '/config/devices/device/' + encodeURIComponent(id));
    window.dispatchEvent(new CustomEvent('location-changed', {detail: {replace: false}}));
  }

  kameraName(n) { return this.d.auswahl.kameras.find(k => k.id === n)?.name || n; }
  freieKameras() { return this.d.auswahl.kameras.filter(k => !this.d.einstellungen.alarm.kameras.includes(k.id)); }

  s_kamera(n) {
    if (!this.d.einstellungen.alarm.kameras.includes(n)) return null;
    const l = this.bilder || [], neu = l.find(b => b.id === n);
    return [this.kameraName(n), '<p class="fuss gruppe">Schickt bei Alarm ein Bild aufs Handy.</p>' + (neu ? this.bild(neu, 'Letztes Bild') : '') +
      (l.length > 1 ? gruppe('', [weiter('bilder', 'Frühere Bilder')]) : '') +
      this.geraet(n) +
      gruppe('', [`<button type="button" class="zeile aktion rot" data-pfad="alarm|kameras" data-wert="${E(n)}">Kamera entfernen</button>`])];
  }
  s_kameraneu() {
    return ['Kamera hinzufügen', gruppe('', this.freieKameras().map(k => `<button type="button" class="zeile aktion" data-pfad="alarm|kameras" data-wert="${E(k.id)}">${E(k.name)}</button>`)) || '<p class="fuss">Keine weiteren Kameras gefunden.</p>'];
  }

  // Nur im Panel: Bilder der Kameras bei Alarm
  s_bild() {
    const {zustand: z} = this.d, l = this.bilder || [], neu = l[0];
    // Bei laufendem Alarm nicht das Bild vom vorigen Mal zeigen
    const da = neu && (z.zustand !== 'alarm' || neu.wann >= z.seit - 1);
    const je = da ? l.filter((b, i) => neu.wann - b.wann < 180 && l.findIndex(x => x.kamera === b.kamera) === i) : [];
    return ['Alarm', (je.length ? je.map(b => this.bild(b, b.kamera)).join('') : `<p class="fuss gruppe">${!this.bilder ? 'Lädt.' : z.zustand === 'alarm' ? 'Das Bild kommt gleich.' : 'Es gibt noch keine Bilder.'}</p>`) +
      (l.length > je.length ? gruppe('', [weiter('bilder', 'Frühere Bilder')]) : '')];
  }
  s_bilder() { return ['Frühere Bilder', (this.bilder || []).map(b => this.bild(b)).join('')]; }
  bild(b, titel) {
    const t = new Date(b.wann * 1000), tag = t.toDateString() === new Date().toDateString() ? 'Heute' : t.toLocaleDateString('de-DE', {day: 'numeric', month: 'long'});
    const text = [tag, t.toLocaleTimeString('de-DE', {hour: '2-digit', minute: '2-digit'}) + ' Uhr', b.grund].filter(Boolean).join(', ');
    return `<div class="gruppe">${titel ? `<h2>${E(titel)}</h2>` : ''}<div class="karte"><img class="bild" loading="lazy" src="${E(b.url)}" alt="${E(b.kamera)}"></div><p class="fuss">${E(text)}</p></div>`;
  }
}

class SentryPanel extends HTMLElement {
  constructor() {
    super();
    const w = this.attachShadow({mode: 'open'});
    w.innerHTML = `<style>${STIL}</style><div class="ganz"><main><button type="button" class="menue" aria-label="Menü"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M4 12h16M4 17h16"/></svg></button><div id="oben"></div><div id="seite"></div><form id="sperre" hidden></form></main><nav aria-label="Bereiche">${BEREICHE.map(([k, n, z]) => `<button type="button" data-b="${k}"><svg viewBox="0 0 24 24" aria-hidden="true">${z}</svg><span>${n}</span></button>`).join('')}</nav></div>`;
    w.querySelector('.menue').onclick = () => this.dispatchEvent(new Event('hass-toggle-menu', {bubbles: true, composed: true}));
    w.querySelector('nav').onclick = e => { const b = e.target.closest('button'); if (b) this.bereich(b.dataset.b); };
    this.seiten = new PanelSeiten(w.getElementById('seite'), (was, daten) => this.befehl(was, daten), () => this.gewechselt(), 'uebersicht');
    this.seiten.gezeichnet = () => this.gezeichnet();
    const s = w.getElementById('sperre');
    s.onsubmit = e => { e.preventDefault(); this.oeffne(); };
    s.oninput = () => this.stellen();
    s.onclick = e => { if (e.target.closest('[data-ab]')) this.brichAb(); };
  }

  set hass(h) {
    const erst = !this._hass;
    this._hass = h;
    this.toggleAttribute('dunkel', !!h.themes?.darkMode);
    if (this.karte) this.karte.hass = h;
    if (erst) { this.bereich('uebersicht'); this.lausche(); if (this.zumBild) this.zeigeBild(); }
  }
  set narrow(n) { this.toggleAttribute('schmal', n); }
  set panel(p) {}
  // Die Mitteilung bei Alarm öffnet /sentry/bild
  set route(r) { if (r?.path === '/bild') { this.zumBild = true; if (this._hass) this.zeigeBild(); } }

  connectedCallback() {
    // Home Assistant kann die Werte setzen, bevor diese Datei fertig geladen ist
    for (const k of ['narrow', 'route', 'hass']) if (Object.hasOwn(this, k)) { const w = this[k]; delete this[k]; this[k] = w; }
    if (this._hass) this.lausche();
  }
  disconnectedCallback() { this.ab?.then(f => f()).catch(() => {}); this.ab = null; }

  lausche() {
    if (this.ab || !this.isConnected) return;
    this.ab = this._hass.connection.subscribeMessage(() => { this.lade(); if (this.beimBild()) this.ladeBilder(); }, {type: 'sentry_alarm/zustand'});
    this.ab.catch(() => { this.ab = null; });
  }

  async lade() {
    try { this.seiten.zeige(await this._hass.callWS({type: 'sentry_alarm/daten'})); } catch (e) { this.seiten.sage(e.message); }
  }

  beimBild() { return ['bild', 'bilder', 'kamera'].includes(this.seiten.pfad.at(-1).split('/')[0]); }

  zeigeBild() {
    this.zumBild = false;
    // Sonst öffnet jedes Neuladen wieder das Bild. Home Assistant muss es wissen, sonst wirkt die nächste Mitteilung nicht
    if (location.pathname.endsWith('/bild')) {
      history.replaceState(history.state, '', '/sentry');
      window.dispatchEvent(new CustomEvent('location-changed', {detail: {replace: true}}));
    }
    this.bereich('uebersicht');
    this.seiten.gehe('bild');
  }

  async ladeBilder() {
    try {
      const jetzt = Date.now(), alt = new Map((this.seiten.bilder || []).map(b => [b.wann + b.id, b])), l = await this._hass.callWS({type: 'sentry_alarm/bilder'});
      // Die Adresse ist jedes Mal neu unterschrieben und gilt eine Stunde. Solange bleibt die alte, sonst lädt jedes Bild neu
      this.seiten.bilder = l.map(b => { const a = alt.get(b.wann + b.id); return a && jetzt - a.geholt < 30 * 6e4 ? a : {...b, geholt: jetzt}; });
      if (this.beimBild()) this.seiten.male();
    } catch (e) { this.seiten.sage(e.message); }
  }

  bereich(b) {
    this.brichAb();
    this.jetzt = b;
    this.lade();
    this.seiten.wurzel(b);
  }

  gewechselt() {
    const w = this.shadowRoot, oben = w.getElementById('oben'), mit = this.jetzt === 'uebersicht' && this.seiten.pfad.length === 1;
    w.querySelectorAll('nav button').forEach(b => b.setAttribute('aria-current', b.dataset.b === this.jetzt));
    if (mit && !this.karte) { this.karte = document.createElement('sentry-alarm-card'); this.karte.hass = this._hass; oben.append(this.karte); }
    oben.hidden = !mit;
    if (this.beimBild()) this.ladeBilder();
    scrollTo(0, 0);
  }

  // ---- Schutz mit dem eigenen Code. Geprüft wird in Home Assistant, hier steht nur die Eingabe

  async befehl(was, daten) {
    const los = () => this._hass.callWS({type: 'sentry_alarm/befehl', was, daten});
    try { return await los(); } catch (e) {
      if (e.translation_key !== 'geschuetzt') throw e;
      // Erst den Code, dann dieselbe Änderung noch einmal
      if (!this.warte) {
        this.warte = {};
        this.warte.fertig = new Promise((ja, nein) => Object.assign(this.warte, {ja, nein}));
        this.gezeichnet();
      }
      await this.warte.fertig;
      return los();
    }
  }

  brichAb() {
    const w = this.warte;
    this.warte = null;
    w?.nein({still: true});
  }

  gezeichnet() {
    const w = this.shadowRoot, s = w.getElementById('sperre'), d = this.seiten.d;
    const zu = !!this.warte || (!d.schutz.offen && ['alarm', 'codes'].includes(this.jetzt)), art = this.warte ? 'warte' : this.jetzt;
    w.getElementById('seite').hidden = zu;
    if (!zu) { s.hidden = true; s.replaceChildren(); }
    else if (s.hidden || s.dataset.art !== art) {
      s.dataset.art = art;
      s.hidden = false;
      s.innerHTML = `<h1>${this.warte ? 'Code eingeben' : BEREICHE.find(b => b[0] === this.jetzt)[1]}</h1><p>Zum Ändern den eigenen Code eingeben.</p>` +
        `<div class="code"><input type="password" inputmode="numeric" pattern="[0-9]*" maxlength="6" autocomplete="off" aria-label="Code">${'<i></i>'.repeat(6)}</div>` +
        '<p class="fehler" role="alert" hidden></p><p class="fuss mitte">Nach fünf falschen Versuchen ist die Eingabe gesperrt.</p><button class="haupt">Weiter</button>' +
        (this.warte ? '<button type="button" class="haupt still" data-ab>Abbrechen</button>' : '') +
        `<p class="fuss">Code vergessen? ${d.geraete.length ? 'Auf der Einstellungsseite von Sentry lässt er sich ändern.' : 'Eine andere Person kann ihn unter „Codes“ ändern.'} Ein Code mit Ablaufdatum genügt hier nicht.</p>`;
      this.stellen();
      s.querySelector('input').focus({preventScroll: true});
      scrollTo(0, 0);
    }
    if (this.jetzt === 'codes' && this.seiten.pfad.length === 1 && !d.personen.length) {
      w.querySelector('#seite .fuss:not(.sperre)').textContent = 'Mit der ersten Person sind Alarm und Codes geschützt. Zum Ändern ist dann ihr Code nötig.';
    }
  }

  stellen() {
    const s = this.shadowRoot.getElementById('sperre'), f = s.querySelector('input');
    f.value = f.value.replace(/\D/g, '');
    s.querySelectorAll('i').forEach((k, i) => { k.className = i < f.value.length ? 'da' : i === f.value.length ? 'dran' : ''; });
  }

  async oeffne() {
    const s = this.shadowRoot.getElementById('sperre'), f = s.querySelector('input'), p = s.querySelector('.fehler');
    if (!f.value || this.prueft) return;
    this.prueft = true;
    try {
      const d = await this._hass.callWS({type: 'sentry_alarm/oeffnen', code: f.value}), w = this.warte;
      this.warte = null;
      if (w) { w.ja(); this.gezeichnet(); } else this.seiten.zeige(d);
    } catch (e) {
      p.textContent = (e.message || 'Das hat nicht geklappt').replace(/([^.!?])$/, '$1.');
      p.hidden = false;
      f.value = '';
      this.stellen();
      f.focus({preventScroll: true});
    } finally { this.prueft = false; }
  }
}
if (!customElements.get('sentry-alarm-panel')) customElements.define('sentry-alarm-panel', SentryPanel);
