// Runde Karte fürs Dashboard, gezeichnet wie das Display von Sentry.

const E = t => String(t ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt() + ';');
const NAMEN = {abwesend: 'Abwesend', zuhause: 'Zuhause', nacht: 'Nacht', urlaub: 'Urlaub'};
// Zeichen der festen Modi: Material Design Icons (Apache 2.0)
const MODUSBILD = {
  abwesend: 'M24 13L20 17V14H11V12H20V9L24 13M4 20V12H1L11 3L18 9.3V10H15.79L11 5.69L6 10.19V18H16V16H18V20H4Z',
  zuhause: 'M10,20V14H14V20H19V12H22L12,3L2,12H5V20H10Z',
  nacht: 'M17.75,4.09L15.22,6.03L16.13,9.09L13.5,7.28L10.87,9.09L11.78,6.03L9.25,4.09L12.44,4L13.5,1L14.56,4L17.75,4.09M21.25,11L19.61,12.25L20.2,14.23L18.5,13.06L16.8,14.23L17.39,12.25L15.75,11L17.81,10.95L18.5,9L19.19,10.95L21.25,11M18.97,15.95C19.8,15.87 20.69,17.05 20.16,17.8C19.84,18.25 19.5,18.67 19.08,19.07C15.17,23 8.84,23 4.94,19.07C1.03,15.17 1.03,8.83 4.94,4.93C5.34,4.53 5.76,4.17 6.21,3.85C6.96,3.32 8.14,4.21 8.06,5.04C7.79,7.9 8.75,10.87 10.95,13.06C13.14,15.26 16.1,16.22 18.97,15.95M17.33,17.97C14.5,17.81 11.7,16.64 9.53,14.5C7.36,12.31 6.2,9.5 6.04,6.68C3.23,9.82 3.34,14.64 6.35,17.66C9.37,20.67 14.19,20.78 17.33,17.97Z',
  urlaub: 'M12,2A9,9 0 0,1 21,11H13V19A3,3 0 0,1 10,22A3,3 0 0,1 7,19V18H9V19A1,1 0 0,0 10,20A1,1 0 0,0 11,19V11H3A9,9 0 0,1 12,2Z',
};
const GEFAHR = {rauch: 'Rauch', wasser: 'Wasser', gas: 'Gas'};
const LEISE = '#9a9aa0';
const T = (y, s, w, f, t, x = 0) => `<text x="${x}" y="${y}" font-size="${s}" font-weight="${w}" fill="${f}">${E(t)}</text>`;
// Eigene Namen können breit sein. Geschätzt, weil die Schrift je nach Gerät eine andere ist
const passend = (t, g, breit) => Math.min(g, Math.floor(breit / [...t].reduce((b, c) => b + (/[MWmw]/.test(c) ? .95 : /[filjtrI .]/.test(c) ? .38 : .64), 0)));
const SCHLOSS = (f, zu) => `<g transform="translate(0 -129) scale(.62)"><path d="${zu ? 'M-23 -14V-37' : 'M-23 -36V-59'}a23 23 0 0 1 46 0V0" fill="none" stroke="#fff" stroke-width="12"/><circle cy="20" r="44" fill="var(--g)"/><circle cy="20" r="38" fill="none" stroke="${f}" stroke-width="14"/><circle cy="20" r="8" fill="#fff"/></g>`;
const SIRENE = '<g transform="translate(0 -119) scale(1.4)" fill="#fff"><path d="M-20 16V0a20 20 0 0 1 40 0v16z"/><rect x="-29" y="20.5" width="58" height="9" rx="4.5"/><path d="M0 -31V-43M-18.200 -25.100L-25.300 -34.800M18.200 -25.100L25.300 -34.800M-29.500 -9.600L-40.900 -13.300M29.500 -9.600L40.900 -13.300" stroke="#fff" stroke-width="5" stroke-linecap="round"/></g>';
const BILD = {
  fenster: 'M1.5 2 8 5H16L22.5 2V22L16 19H8L1.5 22zM8 7V17H16V7zM3.5 5.2V11H6.2V6.4zM3.5 13V18.8L6.2 17.6V13zM20.5 5.2V11H17.8V6.4zM20.5 13V18.8L17.8 17.6V13z',
  tuer: 'M6.4 2H17.6A1.4 1.4 0 0 1 19 3.4V20H22V22H14V23.4L7 22H2V20H5V3.4A1.4 1.4 0 0 1 6.4 2zM10.6 4 14 5.2V20H17V4zM10.15 13.6a1.15 1.15 0 1 0 2.3 0a1.15 1.15 0 1 0-2.3 0z',
  person: 'M9.8 8.9 7 23H9.1L10.9 15L13 17V23H15V15.5L12.9 13.5L13.5 10.5Q15.7 13 19 13V11Q16.1 11 14.7 8.6L13.7 7Q13 6 12 6Q11.9 6 11.6 6Q11.3 6.1 11.2 6.1L6 8.3V13H8V9.6zM14.9 4.9Q14.3 5.5 13.5 5.5Q12.7 5.5 12.1 4.9Q11.5 4.3 11.5 3.5Q11.5 2.7 12.1 2.1Q12.7 1.5 13.5 1.5Q14.3 1.5 14.9 2.1Q15.5 2.7 15.5 3.5Q15.5 4.3 14.9 4.9z',
};
const knopf = (y, t, tu, b = 210) => `<g class="k" role="button" tabindex="0" data-tu="${tu}" aria-label="${E(t)}"><rect x="${-b / 2}" y="${y - 33}" width="${b}" height="66" rx="33" fill="#2c2c2e"/>${T(y, 30, 600, '#fff', t)}</g>`;

const STIL = `:host{display:block}
.r{position:relative;max-width:340px;margin:0 auto;padding:8px;aspect-ratio:1;border-radius:50%;background:var(--ring,#3a3a3c);transition:background .4s}
svg{display:block;width:100%;height:100%;border-radius:50%;background:var(--g);--g:#000;touch-action:manipulation;user-select:none;-webkit-user-select:none}
svg.rot{--g:#c4100c}
text{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Inter,sans-serif;text-anchor:middle;dominant-baseline:central;font-variant-numeric:tabular-nums;pointer-events:none}
.k{cursor:pointer;outline:0}.k:active rect,.k:active path{opacity:.6}.k:focus-visible rect,.k:focus-visible path{stroke:#409cff;stroke-width:4}
.falsch{animation:f .35s}@keyframes f{20%,60%{transform:translateX(-8px)}40%,80%{transform:translateX(8px)}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}`;

// Folgt dem Zustand der Alarmanlage. Läuft sie noch nicht, etwa kurz nach einem Neustart, kommt null und ein neuer Versuch
export function folge(verbindung, nimm) {
  let abo, warten, zu = false;
  const los = () => {
    clearTimeout(warten);
    if (zu) return;
    const jetzt = abo = verbindung.subscribeMessage(z => { if (!zu && abo === jetzt) nimm(z); }, {type: 'sentry_alarm/zustand'}, {resubscribe: false});
    jetzt.catch(() => {
      if (zu || abo !== jetzt) return;
      nimm(null);
      warten = setTimeout(los, 5000);
    });
  };
  verbindung.addEventListener('ready', los);
  los();
  return () => {
    zu = true;
    clearTimeout(warten);
    verbindung.removeEventListener('ready', los);
    abo.then(f => f()).catch(() => {});
  };
}

export class SentryKarte extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode: 'open'}).innerHTML = `<style>${STIL}</style><div class="r"><svg viewBox="-233 -233 466 466" role="group" aria-label="Alarm"></svg></div>`;
    this.svg = this.shadowRoot.querySelector('svg');
    this.svg.addEventListener('click', e => this.tippe(e.target.closest('[data-tu]')?.dataset.tu));
    this.svg.addEventListener('keydown', e => {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); this.tippe(e.target.dataset.tu); }
      else if (/^\d$/.test(e.key) && this.seite === 'code') this.tippe('z' + e.key);
      else if (e.key === 'Escape') this.tippe('zurueck');
    });
    this.seite = 'haupt';
    this.code = '';
  }

  setConfig() {}
  getCardSize() { return 6; }
  getGridOptions() { return {columns: 6, min_columns: 4, rows: 'auto'}; }
  static getStubConfig() { return {}; }

  set hass(h) {
    const neu = !this._hass || this._hass.connection !== h.connection;
    this._hass = h;
    if (!neu) return;
    this.trenne();
    this.verbinde();
  }
  connectedCallback() { if (this._hass) this.verbinde(); }
  disconnectedCallback() {
    clearInterval(this.takt);
    clearTimeout(this.ruhe);
    this.trenne();
  }

  trenne() {
    this.ab?.();
    this.ab = null;
  }

  verbinde() {
    if (!this.isConnected || this.ab) return;
    this.ab = folge(this._hass.connection, z => this.nimm(z));
    clearInterval(this.takt);
    this.takt = setInterval(() => this.male(), 1000);
  }

  nimm(z) {
    if (!z) {
      this.z = null;
      this.seite = 'haupt';
      this.code = this.hinweis = '';
      this.male();
      return;
    }
    // Die Uhr des Geräts, auf dem die Karte läuft, kann falsch gehen
    this.versatz = Date.now() / 1000 - z.jetzt;
    // Wer beim Heimkommen schon den Code tippt, tippt weiter
    const tippt = this.seite === 'code' && !this.ziel && z.code_aus && ['kommt', 'alarm'].includes(z.zustand);
    if (this.z && this.z.zustand !== z.zustand && !tippt) { this.seite = 'haupt'; this.code = ''; this.hinweis = ''; }
    if (this.z?.zustand !== 'kommt' && z.zustand === 'kommt' && !tippt) {
      // Das Ziffernfeld geht von selbst auf und schaltet dann immer aus
      this.ziel = null;
      this.seite = z.code_aus ? 'code' : 'haupt';
    }
    this.z = z;
    this.male();
  }

  async schalte(modus, code) {
    this.hinweis = '';
    try {
      const r = await this._hass.connection.sendMessagePromise({type: 'sentry_alarm/schalten', modus, code: code || null});
      this.seite = 'haupt';
      if (!r.ok) this.hinweis = r.grund === 'offen' ? r.offen.join(', ') + ' offen' : 'Nicht möglich';
    } catch (e) {
      this.hinweis = e.message || 'Keine Verbindung';
      this.svg.classList.add('falsch');
      setTimeout(() => this.svg.classList.remove('falsch'), 400);
    }
    this.code = '';
    this.male();
  }

  tippe(was) {
    if (!was || !this.z) return;
    clearTimeout(this.ruhe);
    const z = this.z;
    if (was === 'zurueck') { this.seite = 'haupt'; this.code = this.hinweis = ''; }
    else if (was === 'ein') { this.hinweis = ''; this.seite = 'modi'; }
    else if (was === 'aus') {
      this.hinweis = '';
      this.ziel = null;
      if (z.code_aus) this.seite = 'code';
      else if (z.zustand === 'an' && this.seite !== 'fragen') this.seite = 'fragen';
      else this.schalte(null);
    } else if (z.modi.includes(was)) {
      this.ziel = was;
      if (z.code_ein) this.seite = 'code';
      else this.schalte(was);
    } else if (was === 'weg') this.code = this.code.slice(0, -1);
    else if (was === 'gut') { if (this.code.length > 3) this.schalte(this.ziel, this.code); }
    else if (was[0] === 'z' && this.code.length < 6) {
      this.hinweis = '';
      this.code += was[1];
      if (this.code.length === 6) this.schalte(this.ziel, this.code);
    }
    if (this.seite !== 'haupt') this.ruhe = setTimeout(() => this.tippe('zurueck'), 30000);
    this.male();
  }

  rest() { return Math.max(0, Math.ceil(this.z.seit + this.z.dauer - (Date.now() / 1000 - this.versatz))); }

  bogen(farbe) {
    const a = Math.min(.9999, this.rest() / this.z.dauer) * 2 * Math.PI, r = 226;
    return `<circle r="${r}" fill="none" stroke="${farbe}" stroke-opacity=".2" stroke-width="9"/><path d="M0 ${-r}A${r} ${r} 0 ${a > Math.PI ? 1 : 0} 1 ${(r * Math.sin(a)).toFixed(1)} ${(-r * Math.cos(a)).toFixed(1)}" fill="none" stroke="${farbe}" stroke-width="9" stroke-linecap="round"/>`;
  }

  ziffern(rot) {
    // Nur, was getippt ist: Leere Kreise verrieten, wie lang der Code ist
    const zahl = this.code.length;
    const f = rot ? '#ef4b45' : '#2c2c2e', feld = (x, y, t, tu, name) => `<g class="k" role="button" tabindex="0" data-tu="${tu}" aria-label="${name || t}"><rect x="${x - 58}" y="${y - 38}" width="116" height="76" rx="20" fill="${f}"/>${T(y, 44, 500, '#fff', t, x)}</g>`;
    const punkte = this.hinweis ? T(-186, 24, 500, rot ? '#fff' : '#ff6961', this.hinweis.length > 24 ? 'Falscher Code' : this.hinweis) : !zahl ? T(-186, 28, 500, '#fff', 'Code') : Array.from({length: zahl}, (_, i) => `<circle cx="${(i - (zahl - 1) / 2) * 26}" cy="-186" r="8" fill="#fff"/>`).join('');
    let s = punkte;
    for (let i = 0; i < 9; i++) s += feld((i % 3 - 1) * 124, -114 + Math.floor(i / 3) * 84, i + 1, 'z' + (i + 1));
    s += feld(0, 138, 0, 'z0');
    const klein = (x, d, tu, name) => `<g class="k" role="button" tabindex="0" data-tu="${tu}" aria-label="${name}"><rect x="${x - 40}" y="98" width="80" height="80" rx="40" fill="#000" fill-opacity="0"/><path transform="translate(${x} 138)" d="${d}" fill="none" stroke="#fff" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></g>`;
    s += this.code ? klein(-104, 'M-16 0L-6 -12H16V12H-6zM0 -4L8 4M8 -4L0 4', 'weg', 'Letzte Ziffer löschen') : klein(-104, 'M-10 -10L10 10M10 -10L-10 10', 'zurueck', 'Abbrechen');
    return s + (this.code.length > 3 ? klein(104, 'M-14 1L-4 11L15 -10', 'gut', 'Bestätigen') : '');
  }

  leiste() {
    const z = [['fenster', this.z.fenster], ['tuer', this.z.tueren], ['person', this.z.bewegung]].filter(([, l]) => l.length), b = z.length * 62 + 32;
    return z.length ? `<rect x="${-b / 2}" y="137" width="${b}" height="60" rx="30" fill="#2c2c2e"/>` + z.map(([n], i) => `<path transform="translate(${(2 * i - z.length + 1) * 31 - 22} 145) scale(1.833)" fill="#ffbe28" fill-rule="evenodd" d="${BILD[n]}"/>`).join('') : '';
  }

  bild() {
    const z = this.z, flaeche = tu => `<rect class="k" role="button" tabindex="0" data-tu="${tu}" aria-label="${tu === 'ein' ? 'Einschalten' : 'Ausschalten'}" x="-233" y="-233" width="466" height="466" fill="#000" fill-opacity="0"/>`;
    if (!z) return ['#3a3a3c', T(0, 44, 600, '#fff', 'Offline') + T(56, 28, 500, LEISE, 'Sentry Alarm')];
    const rot = z.zustand === 'alarm', gefahr = z.gefahren[0];
    if (this.seite === 'code') return [rot ? '#ff3b30' : z.zustand === 'kommt' ? '#000' : '#3a3a3c', (z.zustand === 'kommt' ? this.bogen('#ff453a') : '') + this.ziffern(rot), rot];
    if (rot) return ['#ff3b30', SIRENE + T(0, 92, 600, '#fff', 'Alarm') + T(76, 32, 500, '#ffd5d1', z.ausloeser[0] || '') + T(140, 28, 600, '#fff', 'Antippen') + flaeche('aus'), 1];
    if (gefahr) return ['#ff3b30', SIRENE + T(0, 84, 600, '#fff', GEFAHR[gefahr.art]) + T(76, 32, 500, '#ffd5d1', gefahr.name) + (z.zustand === 'aus' ? '' : flaeche('aus')), 1];
    if (this.seite === 'modi') {
      if (z.modi.length > 4) return ['#30d158', this.kacheln()];
      const n = z.modi.length, h = Math.min(92, 330 / n);
      return ['#30d158', z.modi.map((m, i) => { const y = (i - (n - 1) / 2) * h, offen = z.offen_fuer[m].length; return `<g class="k" role="button" tabindex="0" data-tu="${m}" aria-label="${this.name(m)}${offen ? ', ' + offen + ' offen' : ''}"><rect x="-140" y="${y - h / 2 + 5}" width="280" height="${h - 10}" rx="${(h - 10) / 2}" fill="#2c2c2e"/>${T(offen ? y - 11 : y, 30, 600, '#fff', this.name(m))}${offen ? T(y + 18, 20, 500, '#ffbe28', offen > 1 ? offen + ' offen' : z.offen_fuer[m][0] + ' offen') : ''}</g>`; }).join('')];
    }
    if (z.zustand === 'aus') return ['#30d158', SCHLOSS('#30d158', 0) + T(-4, 72, 600, '#fff', 'Aus') + T(62, 28, 500, this.hinweis ? '#ffbe28' : LEISE, this.hinweis || 'Antippen zum Einschalten') + this.leiste() + flaeche('ein')];
    if (z.zustand === 'geht') return ['#000', this.bogen('#ff9f0a') + T(-78, 124, 500, '#fff', this.rest()) + T(16, 32, 500, LEISE, this.name(z.modus)) + knopf(104, 'Abbrechen', 'aus', 230)];
    if (z.zustand === 'kommt') return ['#000', this.bogen('#ff453a') + T(-78, 124, 500, '#fff', this.rest()) + T(16, 32, 500, LEISE, z.ausloeser[0] || '') + knopf(104, 'Ausschalten', 'aus', 230)];
    if (this.seite === 'fragen') return [this.farbe(z.modus), SCHLOSS(this.farbe(z.modus), 1) + T(-14, passend(this.name(z.modus), 60, 380), 600, '#fff', this.name(z.modus)) + knopf(70, 'Ausschalten', 'aus', 250) + knopf(148, 'Zurück', 'zurueck', 170)];
    return [this.farbe(z.modus), SCHLOSS(this.farbe(z.modus), 1) + T(2, passend(this.name(z.modus), 68, 400), 600, '#fff', this.name(z.modus)) + (z.umgangen.length ? T(66, 28, 500, '#ffbe28', z.umgangen.length > 1 ? z.umgangen.length + ' offen' : z.umgangen[0] + ' offen') : '') + this.leiste() + flaeche('aus')];
  }

  name(m) { return NAMEN[m] || this.z.eigene?.[m]?.name || 'An'; }

  // Symbole und Farben der eigenen Modi. Wer keine hat, lädt sie nicht
  hole() { if (!this.seiten) import('./pages.js' + new URL(import.meta.url).search).then(m => { this.seiten = m; this.male(); }).catch(() => {}); }
  farbe(m) {
    const w = this.z.eigene?.[m]?.farbe;
    if (w === undefined) return '#ff453a';
    this.hole();
    return this.seiten?.schlossfarbe(w) || '#ff453a';
  }

  // Ab fünf Modi in zwei Spalten, mit Zeichen und gelbem Punkt für „noch etwas offen“
  kacheln() {
    const {modi, eigene, offen_fuer} = this.z, reihen = Math.ceil(modi.length / 2), h = reihen > 3 ? 72 : 92;
    this.hole();
    return modi.map((m, i) => {
      const x = i === modi.length - 1 && i % 2 === 0 ? 0 : i % 2 ? 82 : -82, y = (Math.floor(i / 2) - (reihen - 1) / 2) * h;
      const offen = offen_fuer[m].length, bild = MODUSBILD[m] || this.seiten?.SYMBOLE[eigene[m]?.symbol]?.[1] || '', name = this.name(m);
      return `<g class="k" role="button" tabindex="0" data-tu="${m}" aria-label="${E(name)}${offen ? ', ' + offen + ' offen' : ''}"><rect x="${x - 77}" y="${y - h / 2 + 4}" width="154" height="${h - 8}" rx="22" fill="#2c2c2e"/><path transform="translate(${x - 16} ${y - h / 2 + 9}) scale(1.333)" d="${bild}" fill="#fff"/>${offen ? `<circle cx="${x + 30}" cy="${y - h / 2 + 18}" r="6" fill="#ffbe28"/>` : ''}<text x="${x}" y="${y + h / 2 - 20}" font-size="${passend(name, 23, 138)}" font-weight="600" fill="#fff">${E(name)}</text></g>`;
    }).join('');
  }

  male() {
    const [ring, bild, rot] = this.bild();
    if (bild === this.alt) return;
    const fokus = this.shadowRoot.activeElement?.dataset?.tu;
    this.alt = bild;
    this.svg.innerHTML = bild;
    this.svg.classList.toggle('rot', !!rot);
    this.shadowRoot.querySelector('.r').style.setProperty('--ring', ring);
    if (fokus) this.svg.querySelector(`[data-tu="${fokus}"]`)?.focus();
  }
}

if (!customElements.get('sentry-alarm-card')) {
  customElements.define('sentry-alarm-card', SentryKarte);
  (window.customCards ||= []).push({type: 'sentry-alarm-card', name: 'Sentry Alarm', description: 'Runde Karte zum Ein- und Ausschalten', preview: false});
}
