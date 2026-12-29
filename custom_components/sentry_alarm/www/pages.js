// Seiten der Alarmanlage. Dieselbe Datei läuft im Panel von Home Assistant und auf der
// Einstellungsseite des Geräts. Sie kennt nur Daten hinein und Befehle hinaus.

const E = t => String(t ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt() + ';');
const PFEIL = '<svg class="pf" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7"/></svg>';
const MODI = {abwesend: 'Abwesend', zuhause: 'Zuhause', nacht: 'Nacht', urlaub: 'Urlaub'};
const ARTEN = {fenster: 'Fenster', tuer: 'Tür', bewegung: 'Bewegung', rauch: 'Rauch', wasser: 'Wasser', gas: 'Gas', manipulation: 'Manipulation', sonstige: 'Sonstige'};
const GRUPPEN = [['Türen', ['tuer']], ['Fenster', ['fenster', 'sonstige']], ['Bewegung', ['bewegung']], ['Rauch, Wasser, Gas', ['rauch', 'wasser', 'gas']], ['Manipulation', ['manipulation']]];
// Was je Modus wählbar ist. Der Rest wird immer überwacht
const JE_MODUS = GRUPPEN.slice(0, 3), IMMER = ['rauch', 'wasser', 'gas', 'manipulation'];
const ADRESSE = {zigbee: 'Zigbee-Adresse', mac: 'MAC-Adresse', bluetooth: 'Bluetooth-Adresse', upnp: 'UPnP-Adresse'};
const EREIGNISSE = {eingeschaltet: 'Eingeschaltet', ausgeschaltet: 'Ausgeschaltet', offen: 'Offen beim Einschalten', fehlgeschlagen: 'Einschalten fehlgeschlagen', kommt: 'Countdown zum Ausschalten', hinweis: 'Bewegung bei nur einem Melder', manipulation: 'Manipulation', stoerung: 'Batterie leer oder Sensor stumm', falscher_code: 'Falscher Code'};
const ZEICHEN = {
  kameras: '<path d="M4 8.5A1.5 1.5 0 0 1 5.5 7H8l1.5-2h5L16 7h2.5A1.5 1.5 0 0 1 20 8.5v9a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 17.5z"/><circle cx="12" cy="12.7" r="3.4"/>',
  saugroboter: '<circle cx="12" cy="12" r="8.7"/><circle cx="12" cy="13.2" r="2.6"/><path d="M4.6 7.8c4.5-1.6 10.3-1.6 14.8 0"/>',
  sensoren: '<rect x="4" y="3.5" width="6" height="17" rx="1.8"/><path d="M7 7.5v.01M13.5 9.2a4.5 4.5 0 0 1 0 5.6M16.7 6.5a8.7 8.7 0 0 1 0 11"/>',
  bewegung: '<circle cx="13" cy="4.5" r="1.8"/><path d="M8 11l3-3 3 1 2 3 3 1M11 8l-1 6 3 2.5V21M10 14l-2 7"/>',
  alarm: '<path d="M7 17v-5a5 5 0 0 1 10 0v5zM5 20h14M12 2.5v1.8M4.5 5.5l1.3 1.3M19.5 5.5l-1.3 1.3"/>',
  mitteilungen: '<path d="M6 10a6 6 0 0 1 12 0c0 5 2 6.5 2 6.5H4S6 15 6 10zM10 20a2.3 2.3 0 0 0 4 0"/>',
  schloss: '<path d="M6 21V4.5A1.5 1.5 0 0 1 7.5 3h9A1.5 1.5 0 0 1 18 4.5V21M3.5 21h17"/><circle cx="14.5" cy="12.5" r="1"/>',
  codes: '<rect x="5" y="10.5" width="14" height="10" rx="2.5"/><path d="M8 10.5V7.5a4 4 0 0 1 8 0v3"/>',
};
const SAUGER = {saugt: 'Saugt', zurueck: 'Fährt zurück', laedt: 'Lädt', station: 'In der Station', pause: 'Pause', steht: 'Steht', stoerung: 'Störung', unklar: 'Nicht erreichbar'};
const dauer = s => !s ? 'Sofort' : s < 120 || s % 60 ? s + ' s' : s / 60 + ' min';
const anzahl = l => l.length ? String(l.length) : 'Aus';
// Wie in der Integration: Gruppen werden ergänzt, alles andere ersetzt
const mische = (alt, neu) => neu && typeof neu === 'object' && !Array.isArray(neu) ? Object.entries(neu).reduce((o, [k, w]) => ({...o, [k]: mische(o[k], w)}), {...alt}) : neu;

// ---- Bausteine

// Kleine Batterie, gefüllt nach Ladung. 0 heißt nur „leer“, dann nennt der Sensor keine Prozente
const akku = b => b === null || b === undefined ? '' : `<small class="akku${b <= 15 ? ' schwach' : ''}"><svg viewBox="0 0 27 13" aria-hidden="true"><rect x=".75" y=".75" width="22.5" height="11.5" rx="3.6"/><rect class="voll" x="2.5" y="2.5" width="${(Math.max(8, Math.min(100, b)) * .19).toFixed(1)}" height="8" rx="2"/><path d="M25.5 4.7v3.6"/></svg><span class="nur">Batterie </span>${b ? b + ' %' : 'Leer'}</small>`;

const gruppe = (titel, zeilen, fuss) => {
  const z = zeilen.filter(Boolean);
  return z.length ? `<div class="gruppe">${titel ? `<h2>${E(titel)}</h2>` : ''}<div class="karte">${z.join('')}</div>${fuss ? `<p class="fuss">${E(fuss)}</p>` : ''}</div>` : '';
};
const weiter = (seite, name, wert, zeichen, unten = '') => `<button type="button" class="zeile weiter" data-seite="${E(seite)}">${zeichen ? `<svg class="ic" viewBox="0 0 24 24" aria-hidden="true">${ZEICHEN[zeichen]}</svg>` : ''}<span>${E(name)}${unten}</span><output>${E(wert)}</output>${PFEIL}</button>`;
const text = (name, wert) => `<div class="zeile"><div>${E(name)}</div><output>${E(wert)}</output></div>`;
const schalter = (name, an, daten) => `<div class="zeile"><div>${E(name)}</div><button type="button" class="schalter" role="switch" aria-label="${E(name)}" aria-checked="${!!an}" ${daten}></button></div>`;
const wahl = (name, wert, moeglich, daten) => `<div class="zeile"><div>${E(name)}</div><select aria-label="${E(name)}" ${daten}>${moeglich.map(([w, t]) => `<option value="${E(w)}"${String(w) === String(wert ?? '') ? ' selected' : ''}>${E(t)}</option>`).join('')}</select></div>`;
const feld = (name, wert, platz, daten, art = 'text') => `<label class="zeile"><span>${E(name)}</span><input class="${art === 'date' || art === 'time' ? 'tag' : 'wert'}" type="${art}" value="${E(wert)}" placeholder="${E(platz)}" autocomplete="off" maxlength="60" ${daten}></label>`;
const kreis = dazu => `<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="11" fill="${dazu ? '#2fb950' : 'var(--rot)'}"/><path d="M7 12h10${dazu ? 'M12 7v10' : ''}"/></svg>`;
const aktion = (name, daten, rot) => `<button type="button" class="zeile aktion${rot ? ' rot' : ''}" ${daten}>${E(name)}</button>`;

export class Seiten {
  /**
   * wohin: Element, in dem die Seiten stehen
   * befehl(was, daten): schickt eine Änderung, liefert {antwort, daten}
   * gewechselt(seite): nach jedem Seitenwechsel
   */
  constructor(wohin, befehl, gewechselt = () => {}, start = 'alarm') {
    this.ort = wohin;
    this.befehl = befehl;
    this.gewechselt = gewechselt;
    this.start = start;
    this.pfad = [start];
    this.entwurf = {};
    this.laufend = 0;
    wohin.addEventListener('click', e => this.klick(e));
    wohin.addEventListener('change', e => this.geaendert(e));
  }

  zeige(daten) {
    if (this.laufend) return;
    this.d = this.sicher = daten;
    if (!this.ort.contains(this.tippt())) this.male();
  }

  // Beim Tippen nicht neu zeichnen, sonst springt das Feld weg
  tippt() {
    const a = this.ort.getRootNode().activeElement;
    return a && a.matches('input') ? a : null;
  }

  gehe(seite) {
    this.pfad.push(seite);
    this.entwurf = {};
    this.wechsel();
  }

  wurzel(seite) {
    this.pfad = [seite];
    this.wechsel();
  }

  zurueck() {
    if (this.pfad.length < 2) return false;
    this.pfad.pop();
    this.entwurf = {};
    this.wechsel();
    return true;
  }

  wechsel() {
    this.male();
    this.gewechselt(this.pfad[this.pfad.length - 1]);
    this.ort.querySelector('h1')?.focus({preventScroll: true});
  }

  baue(seite) {
    const [name, ...rest] = seite.split('/');
    return this['s_' + name](rest.join('/'));
  }

  male() {
    if (!this.d) return;
    let seite = this.pfad[this.pfad.length - 1], bau = this.baue(seite);
    while (!bau && this.pfad.length > 1) {
      this.pfad.pop();
      seite = this.pfad[this.pfad.length - 1];
      bau = this.baue(seite);
    }
    const [titel, inhalt] = bau;
    const vor = this.pfad.length > 1 ? this.baue(this.pfad[this.pfad.length - 2])[0] : '';
    this.ort.innerHTML = (vor ? `<button type="button" class="zur" data-zurueck><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg><span>${E(vor)}</span></button>` : '') +
      `<h1 tabindex="-1">${E(titel)}</h1><p class="fehler" role="alert" hidden></p>` +
      (this.d.zustand.zustand === 'aus' ? '' : '<p class="fuss sperre">Ändern geht nur bei ausgeschaltetem Alarm.</p>') + inhalt;
    if (this.fehler) this.sage(this.fehler);
  }

  sage(t) {
    const p = this.ort.querySelector('.fehler');
    if (p) { p.textContent = t; p.hidden = !t; }
  }

  // ---- Eingaben

  async tu(was, daten) {
    this.fehler = '';
    this.laufend++;
    try {
      const r = await this.befehl(was, daten);
      this.sicher = r.daten;
      // Erst nach der letzten Änderung, sonst springt ein Schalter kurz zurück
      if (!--this.laufend) {
        this.d = r.daten;
        this.male();
      }
      return r.antwort || {};
    } catch (e) {
      if (!--this.laufend) this.d = this.sicher;
      this.fehler = e.still ? '' : (e.message || 'Das hat nicht geklappt').replace(/([^.!?])$/, '$1.');
      this.male();
      this.fehler = '';
      return null;
    }
  }

  // „modi.nacht.gehen“ wird zu {modi: {nacht: {gehen: …}}}. Entitäten enthalten selbst Punkte, daher |
  setze(pfad, wert) {
    const teil = pfad.split('|').reduceRight((w, k) => ({[k]: w}), wert);
    this.d = {...this.d, einstellungen: mische(this.d.einstellungen, teil)};
    this.male();
    return this.tu('aendere', {teil});
  }

  hole(pfad) {
    return pfad.split('|').reduce((o, k) => o?.[k], this.d.einstellungen);
  }

  async klick(e) {
    const k = e.target.closest('button');
    if (!k) return;
    const {seite, pfad, wert, tu} = k.dataset;
    if ('zurueck' in k.dataset) this.zurueck();
    else if (seite) this.gehe(seite);
    else if (tu) await this['t_' + tu](wert, k);
    else if (pfad) {
      if (wert === undefined) return this.setze(pfad, !this.hole(pfad));
      const liste = this.hole(pfad);
      await this.setze(pfad, liste.includes(wert) ? liste.filter(x => x !== wert) : [...liste, wert]);
    }
  }

  async geaendert(e) {
    const {pfad, ja, entwurf, zahl, person} = e.target.dataset, w = e.target.value;
    if (ja) await this.setze(ja, !!w);
    else if (pfad) await this.setze(pfad, zahl !== undefined ? +w : w === '' && e.target.matches('select') ? null : w);
    else if (person) await this.personFeld(person, w);
    else if (entwurf) this.entwurf[entwurf] = w;
  }

  // ---- Seiten: jede liefert Titel und Inhalt

  s_uebersicht() {
    const {einstellungen: e, sensoren} = this.d, alle = Object.keys(e.sensoren);
    const zeige = (t, l, w) => gruppe(t, l.map(n => weiter('sensor/' + n, sensoren[n].name, w(n), '', t === 'Störung' ? akku(sensoren[n].batterie) : '')));
    const kontakt = n => e.sensoren[n].an && ['fenster', 'tuer', 'sonstige'].includes(e.sensoren[n].art);
    const gestoert = alle.filter(n => e.sensoren[n].an && (sensoren[n].stoerung || sensoren[n].lage === 'unklar'));
    const offen = alle.filter(n => kontakt(n) && sensoren[n].lage === 'offen');
    return ['Übersicht',
      (alle.length ? '' : gruppe('', [weiter('alarm', 'Alarm einrichten', '')], 'Es sind noch keine Sensoren ausgewählt.')) +
      (offen.length || !alle.some(kontakt) ? zeige('Fenster und Türen', offen, () => 'Offen') : gruppe('', [weiter('sensoren', 'Fenster und Türen', gestoert.some(kontakt) ? 'Störung' : 'Alle zu')])) +
      zeige('Störung', gestoert, n => sensoren[n].stoerung === 'batterie' ? 'Batterie leer' : 'Nicht erreichbar')];
  }

  s_geraete() {
    const l = this.d.geraete || [];
    return ['Geräte', gruppe('', this.kameraUndSauger()) + l.map(g => gruppe(l.length > 1 ? g.name : '', [text(l.length > 1 ? 'Zustand' : g.name, g.verbunden ? 'Verbunden' : 'Nicht erreichbar'), g.version && text('Version', g.version), g.braucht && '<div class="zeile rot">Zu alt für Sentry Alarm</div>'], g.braucht && `Sentry Alarm braucht mindestens Firmware ${g.braucht}. Der Alarm läuft weiter, einzelne Einstellungen können fehlen. Aktualisiert wird am Gerät unter „Softwareupdate“.`)).join('') +
      `<p class="fuss">${l.length ? 'Weitere Geräte' : 'Noch kein Sentry gekoppelt. Neue Geräte'} im selben WLAN findet Home Assistant selbst, unter „Einstellungen“, „Geräte &amp; Dienste“.</p>`];
  }

  s_alarm() {
    const {einstellungen: e, personen} = this.d, da = Object.keys(e.sensoren).length;
    const zeiten = m => !m.an ? 'Aus' : m.gehen === m.kommen ? dauer(m.gehen) : `${dauer(m.gehen)} / ${dauer(m.kommen)}`;
    return ['Alarm',
      gruppe('Modi', Object.keys(MODI).map(m => weiter('modus/' + m, MODI[m], zeiten(e.modi[m])))) +
      gruppe('', [
        weiter('sensoren', 'Sensoren', da || 'Keine', 'sensoren'),
        ...this.kameraUndSauger(),
        weiter('bewegung', 'Bewegung', e.bewegung.regel === 'eins' ? 'Ab einem Melder' : 'Ab zwei Meldern', 'bewegung'),
        weiter('beialarm', 'Bei Alarm', [e.alarm.sirenen.length && 'Sirene', e.alarm.lichter.length && 'Licht'].filter(Boolean).join(', ') || 'Aus', 'alarm'),
        weiter('mitteilungen', 'Mitteilungen', anzahl(e.mitteilungen.dienste), 'mitteilungen'),
        weiter('schloss', 'Schloss', e.schloss.entitaet ? 'An' : 'Aus', 'schloss'),
        weiter('codes', 'Personen und Codes', personen.length || 'Keine', 'codes'),
      ])];
  }

  s_modus(m) {
    const {einstellungen: e, sensoren} = this.d, k = e.modi[m];
    const zeiten = w => [...new Set([0, 10, 15, 20, 30, 45, 60, 90, 120, 180, 240, w])].sort((a, b) => a - b).map(s => [s, dauer(s)]);
    const alle = Object.entries(e.sensoren).filter(([, s]) => s.an), da = JE_MODUS.flatMap(([, arten]) => alle.filter(([, s]) => arten.includes(s.art) && s.modi.includes(m)));
    const zeile = ([n, s]) => {
      const x = sensoren[n], name = x.name + (s.art === 'bewegung' && !/beweg|melder|präsenz/i.test(x.name) ? ' (Bewegung)' : ''), offen = x.lage === 'offen';
      return `<div class="zeile mit"><button type="button" class="rund" aria-label="${E(name)} entfernen" data-pfad="sensoren|${E(n)}|modi" data-wert="${m}">${kreis()}</button>` +
        `<button type="button" class="auf" data-seite="sensor/${E(n)}"><span>${E(name)}</span><output>${x.lage === 'unklar' ? 'Nicht erreichbar' : s.art === 'bewegung' ? (offen ? 'Erkannt' : '') : offen ? 'Offen' : 'Zu'}</output>${PFEIL}</button></div>`;
    };
    return [MODI[m],
      gruppe('', [
        schalter('Verfügbar', k.an, `data-pfad="modi|${m}|an"`),
        k.an && wahl('Zeit zum Rausgehen', k.gehen, zeiten(k.gehen), `data-zahl data-pfad="modi|${m}|gehen"`),
        k.an && wahl('Zeit zum Ausschalten', k.kommen, zeiten(k.kommen), `data-zahl data-pfad="modi|${m}|kommen"`),
      ]) +
      (k.an ? gruppe('Überwacht', [...da.map(zeile), weiter('dazu/' + m, 'Geräte hinzufügen', '').replace('weiter', 'weiter blau')], alle.some(([, s]) => IMMER.includes(s.art)) ? 'Rauch, Wasser, Gas und Manipulation werden immer überwacht.' : '') : '')];
  }

  s_dazu(m) {
    const {einstellungen: e, sensoren, auswahl} = this.d;
    const dazu = (name, daten) => `<button type="button" class="zeile mit" ${daten}><span class="rund">${kreis(1)}</span><span>${E(name)}</span></button>`;
    const fehlt = arten => Object.entries(e.sensoren).filter(([, s]) => s.an && arten.includes(s.art) && !s.modi.includes(m));
    return ['Geräte hinzufügen', (JE_MODUS.map(([t, arten]) => gruppe(t, fehlt(arten).map(([n]) => dazu(sensoren[n].name, `data-pfad="sensoren|${E(n)}|modi" data-wert="${m}"`)))).join('') +
      gruppe('Noch nicht in Sentry', auswahl.sensoren.filter(s => !IMMER.includes(s.art)).map(s => dazu(s.name, `data-tu="dazu" data-wert="${E(s.id)}"`)), `Kommen auch unter „Sensoren“ dazu und werden zuerst nur bei „${MODI[m]}“ überwacht.`)) || '<p class="fuss">Keine weiteren Geräte gefunden.</p>'];
  }

  s_sensoren() {
    const {einstellungen: e, sensoren, auswahl} = this.d;
    const lage = (n, s) => sensoren[n].stoerung === 'batterie' ? 'Batterie leer' : sensoren[n].lage === 'unklar' ? 'Nicht erreichbar' : !s.an ? 'Aus' : ['fenster', 'tuer', 'sonstige'].includes(s.art) ? (sensoren[n].lage === 'offen' ? 'Offen' : 'Zu') : sensoren[n].lage === 'offen' ? 'Erkannt' : '';
    const da = Object.keys(MODI).filter(m => e.modi[m].an);
    const wann = s => !s.an ? '' : IMMER.includes(s.art) ? 'Immer' : da.every(m => s.modi.includes(m)) ? 'Alle Modi' : da.filter(m => s.modi.includes(m)).map(m => MODI[m]).join(', ') || 'Kein Modus';
    const unter = (n, s) => { const t = wann(s) + akku(sensoren[n].batterie); return t && `<small class="wann">${t}</small>`; };
    return ['Sensoren',
      GRUPPEN.map(([t, arten]) => gruppe(t, Object.entries(e.sensoren).filter(([, s]) => arten.includes(s.art)).map(([n, s]) => weiter('sensor/' + n, sensoren[n].name, lage(n, s), '', unter(n, s))))).join('') +
      gruppe('', [weiter('neu', 'Sensor hinzufügen', auswahl.sensoren.length)])];
  }

  // ---- Kameras, Saugroboter und das Gerät hinter einer Entität

  kameraUndSauger() {
    const {alarm, bewegung} = this.d.einstellungen;
    return [weiter('kameras', 'Kameras', alarm.kameras.length || 'Keine', 'kameras'), weiter('saugroboter', 'Saugroboter', bewegung.saugroboter.length || 'Keine', 'saugroboter')];
  }
  s_kameras() {
    const da = this.d.einstellungen.alarm.kameras, frei = this.freieKameras().length;
    return ['Kameras', gruppe('', da.map(n => weiter('kamera/' + n, this.kameraName(n), 'Bild bei Alarm'))) + gruppe('', [frei && weiter('kameraneu', 'Kamera hinzufügen', frei)]) ||
      '<p class="fuss">Keine Kamera in Home Assistant gefunden.</p>'];
  }
  s_saugroboter() {
    const da = this.d.einstellungen.bewegung.saugroboter, frei = this.freieSauger().length;
    return ['Saugroboter', gruppe('', da.map(n => { const b = akku(this.d.zustand.sauger?.[n]?.akku); return weiter('sauger/' + n, this.saugerName(n), this.saugt(n), '', b && `<small class="wann">${b}</small>`); })) +
      gruppe('', [frei && weiter('saugerneu', 'Saugroboter hinzufügen', frei)]) || '<p class="fuss">Kein Saugroboter in Home Assistant gefunden.</p>'];
  }

  kameraName(n) { return this.d.auswahl.kameras.find(k => k.id === n)?.name || n; }
  freieKameras() { return this.d.auswahl.kameras.filter(k => !this.d.einstellungen.alarm.kameras.includes(k.id)); }
  // Bilder und Wege in Home Assistant gibt es nur dort
  kameraBilder() { return gruppe('', [text('Live-Bild', 'In Home Assistant'), text('Bei Alarm', 'Bild aufs Handy')], 'Zu sehen in Home Assistant unter „Sentry“, „Geräte“, „Kameras“.'); }
  oeffnen() { return ''; }

  s_kamera(n) {
    if (!this.d.einstellungen.alarm.kameras.includes(n)) return null;
    return [this.kameraName(n), this.kameraBilder(n) + this.geraet(n) +
      gruppe('', [aktion('Kamera entfernen', `data-pfad="alarm|kameras" data-wert="${E(n)}"`, 1)])];
  }
  s_kameraneu() {
    return ['Kamera hinzufügen', gruppe('', this.freieKameras().map(k => aktion(k.name, `data-pfad="alarm|kameras" data-wert="${E(k.id)}"`))) || '<p class="fuss">Keine weiteren Kameras gefunden.</p>'];
  }

  saugerName(n) { return this.d.auswahl.saugroboter.find(s => s.id === n)?.name || n; }
  freieSauger() { return this.d.auswahl.saugroboter.filter(s => !this.d.einstellungen.bewegung.saugroboter.includes(s.id)); }
  saugt(n) { return SAUGER[this.d.zustand.sauger?.[n]?.zustand] || ''; }
  s_sauger(n) {
    if (!this.d.einstellungen.bewegung.saugroboter.includes(n)) return null;
    const b = this.d.zustand.sauger?.[n]?.akku;
    return [this.saugerName(n), gruppe('', [text('Zustand', this.saugt(n)), typeof b === 'number' && text('Akku', b + ' %')], 'Solange er fährt, zählt Bewegung nicht. Fenster und Türen bleiben überwacht.') + this.geraet(n) +
      gruppe('', [aktion('Saugroboter entfernen', `data-pfad="bewegung|saugroboter" data-wert="${E(n)}"`, 1)])];
  }
  s_saugerneu() {
    return ['Saugroboter hinzufügen', gruppe('', this.freieSauger().map(s => aktion(s.name, `data-pfad="bewegung|saugroboter" data-wert="${E(s.id)}"`)), 'Solange er fährt, zählt Bewegung nicht. Fenster und Türen bleiben überwacht.') || '<p class="fuss">Keine weiteren Saugroboter gefunden.</p>'];
  }

  geraet(n) {
    const g = this.d.herkunft?.[n];
    if (!g) return '';
    return gruppe('Gerät', [...[['Name', g.name], ['Bereich', g.bereich], ['Hersteller', g.hersteller], ['Modell', g.modell], ['Version', g.version], ['Hardware', g.hardware], ['Seriennummer', g.seriennummer],
      ...(g.adressen || []).map(([art, w]) => [ADRESSE[art] || 'Adresse', w]), ['Verbunden über', g.ueber], ['Entität', n]].map(([k, w]) => w && text(k, w).replace('<output>', '<output class="kopierbar">')), this.oeffnen(g)]);
  }

  s_neu() {
    const a = this.d.auswahl.sensoren;
    return ['Sensor hinzufügen', GRUPPEN.map(([t, arten]) => gruppe(t, a.filter(s => arten.includes(s.art)).map(s => aktion(s.name, `data-tu="neu" data-wert="${E(s.id)}"`)))).join('') || '<p class="fuss">Keine weiteren Sensoren gefunden.</p>'];
  }

  melder() { return Object.entries(this.d.einstellungen.sensoren).filter(([, s]) => s.art === 'bewegung').map(([n]) => n); }
  async t_melder(mit, k) { await this.tu('melder', {id: this.pfad.at(-1).slice(7), mit, an: k.getAttribute('aria-checked') !== 'true'}); }

  s_sensor(n) {
    const s = this.d.einstellungen.sensoren[n], x = this.d.sensoren[n];
    if (!s) return null;
    const p = 'sensoren|' + E(n), kontakt = ['fenster', 'tuer', 'sonstige'].includes(s.art), immer = !kontakt && s.art !== 'bewegung';
    return [x.name,
      gruppe('', [
        wahl('Art', s.art, Object.entries(ARTEN), `data-pfad="${p}|art"`),
        text('Zustand', x.lage === 'unklar' ? 'Nicht erreichbar' : kontakt ? (x.lage === 'offen' ? 'Offen' : 'Geschlossen') : x.lage === 'offen' ? 'Erkannt' : 'Ruhig'),
        x.batterie !== null && `<div class="zeile"><div>Batterie</div>${akku(x.batterie)}</div>`,
        schalter('Sensor aktiv', s.an, `data-pfad="${p}|an"`),
      ], !s.an ? 'Ausgeschaltet löst er keinen Alarm aus und meldet nichts.' : '') +
      (!s.an ? '' : immer ? gruppe('', [text('Überwacht bei', 'Immer')], 'Auch bei ausgeschaltetem Alarm.') : gruppe('Überwacht bei', Object.keys(MODI).filter(m => this.d.einstellungen.modi[m].an).map(m => schalter(MODI[m], s.modi.includes(m), `data-pfad="${p}|modi" data-wert="${m}"`))) +
        (kontakt ? gruppe('', [wahl('Alarm', s.sofort ? 1 : '', [[1, 'Sofort'], ['', 'Nach Countdown']], `data-ja="${p}|sofort"`)], '„Nach Countdown“ lässt Zeit zum Ausschalten, zum Beispiel an der Wohnungstür.') +
          gruppe('', [wahl('Offen beim Einschalten', s.umgehen ? 1 : '', [[1, 'Übergehen'], ['', 'Nicht einschalten']], `data-ja="${p}|umgehen"`)], 'Übergangene Sensoren werden wieder überwacht, sobald sie geschlossen wurden.')
          : gruppe('Zählt als einer mit', this.melder().filter(m => m !== n).map(m => schalter(this.d.sensoren[m].name, x.zusammen?.includes(m), `data-tu="melder" data-wert="${E(m)}"`)), 'Für Melder, die dieselbe Person sehen, zum Beispiel in offenen Räumen.'))) +
      this.geraet(n) +
      gruppe('', [aktion('Sensor entfernen', `data-tu="weg" data-wert="${E(n)}"`, 1)])];
  }

  s_bewegung() {
    const {einstellungen: {bewegung: b}, auswahl: a, sensoren} = this.d;
    const gruppen = b.regel === 'zwei' ? this.melder().map(n => [n, ...(sensoren[n].zusammen || [])]).filter(([n, ...rest], i, alle) => rest.length && !alle.slice(0, i).some(g => g.includes(n))) : [];
    return ['Bewegung',
      gruppe('', [
        wahl('Alarm', b.regel, [['zwei', 'Ab zwei Meldern'], ['eins', 'Ab einem Melder']], 'data-pfad="bewegung|regel"'),
        b.regel === 'zwei' && wahl('Innerhalb von', b.zeit, [...new Set([60, 120, 180, 300, 600, 900, b.zeit])].sort((x, y) => x - y).map(s => [s, s % 60 ? s + ' s' : s / 60 + ' min']), 'data-zahl data-pfad="bewegung|zeit"'),
      ], b.regel === 'zwei' ? 'Meldet nur einer, ist das ein Hinweis, kein Alarm.' + (gruppen.length ? ' Zusammengefasste Melder zählen als einer.' : '') : 'Jede erkannte Bewegung löst Alarm aus.') +
      gruppe('Zählen als einer', gruppen.map(g => text(g.map(n => sensoren[n].name).join(', '), '')), 'Ändern beim jeweiligen Melder unter „Sensoren“.') +
      (a.saugroboter.length ? '<p class="fuss">Solange ein Saugroboter fährt, zählt Bewegung nicht.</p>' : '')];
  }

  s_beialarm() {
    const {einstellungen: {alarm: k}, auswahl: a} = this.d;
    const liste = (titel, was, l, fuss) => gruppe(titel, l.map(x => schalter(x.name, k[was].includes(x.id), `data-pfad="alarm|${was}" data-wert="${E(x.id)}"`)), fuss);
    const schalterliste = a.schalter.filter(x => k.sirenen.includes(x.id));
    const fremd = k.sirenen.filter(n => !/^(siren|switch)\./.test(n)).map(n => ({id: n, name: n}));
    return ['Bei Alarm',
      gruppe('', [wahl('Dauer', k.dauer, [...new Set([60, 120, 180, 300, 600, k.dauer])].filter(Boolean).sort((x, y) => x - y).map(s => [s, s % 60 ? s + ' s' : s / 60 + ' min']).concat([[0, 'Bis zum Ausschalten']]), 'data-zahl data-pfad="alarm|dauer"')], 'Danach bleibt die Anlage eingeschaltet.') +
      liste('Sirene', 'sirenen', [...a.sirenen, ...schalterliste, ...fremd]) +
      gruppe('', [weiter('schalter', 'Schaltsteckdose als Sirene', schalterliste.length || ''), k.sirenen.length && schalter('Auch bei Rauch und Wasser', k.sirene_bei_gefahr, 'data-pfad="alarm|sirene_bei_gefahr"')]) +
      liste('Licht einschalten', 'lichter', a.lichter)];
  }

  s_schalter() {
    const {einstellungen: {alarm: k}, auswahl: a} = this.d;
    return ['Schaltsteckdose als Sirene', gruppe('', a.schalter.map(x => schalter(x.name, k.sirenen.includes(x.id), `data-pfad="alarm|sirenen" data-wert="${E(x.id)}"`))) || '<p class="fuss">Keine Schaltsteckdosen gefunden.</p>'];
  }

  s_mitteilungen() {
    const {einstellungen: {mitteilungen: k}, auswahl: a} = this.d;
    return ['Mitteilungen',
      gruppe('Senden an', a.dienste.map(x => schalter(x.name, k.dienste.includes(x.id), `data-pfad="mitteilungen|dienste" data-wert="${E(x.id)}"`)).concat(k.dienste.length ? [aktion('Testnachricht senden', 'data-tu="test"')] : []), a.dienste.length ? 'Handys mit der Home-Assistant-App erscheinen hier von selbst.' : '') +
      (a.dienste.length ? '' : '<p class="fuss">Kein Handy gefunden. In der Home-Assistant-App anmelden, dann erscheint es hier.</p>') +
      gruppe('Mitteilung bei', Object.entries(EREIGNISSE).map(([x, t]) => schalter(t, k.ereignisse[x], `data-pfad="mitteilungen|ereignisse|${x}"`)), 'Alarm, Rauch, Wasser und Gas werden immer gemeldet.')];
  }

  s_schloss() {
    const {einstellungen: {schloss: k}, auswahl: a, nuki} = this.d, p = 'data-pfad="schloss|';
    const mit = (l, leer) => [['', leer], ...l.map(x => [x.id, x.name])];
    const zeit = (n, w, f) => feld(n, w, '', `${p}${f}"`, 'time');
    return ['Schloss',
      gruppe('', [
        wahl('Schloss', k.entitaet, mit(a.schloesser, 'Keins'), p + 'entitaet"'),
        k.entitaet && wahl('Türkontakt', k.tuer, mit(a.kontakte, 'Keiner'), p + 'tuer"'),
      ], !a.schloesser.length ? 'Kein Türschloss in Home Assistant gefunden.' : nuki && k.entitaet && !k.tuer ? 'Mit Türkontakt kann der Alarm auch beim Gehen angehen und nach Auto Unlock wieder an.' : '') +
      (!k.entitaet ? '' :
        gruppe('Ausschalten', [
          schalter('Beim Aufschließen', k.aus, p + 'aus"'),
          nuki && k.aus && k.tuer && schalter('Ohne Türöffnen wieder an', k.zurueck, p + 'zurueck"'),
        ], nuki ? 'Gilt für Fingerabdruck, Code, App und Auto Unlock.' + (k.tuer && k.aus ? ' Öffnet nach Auto Unlock 3 Minuten niemand die Tür, geht der Alarm wieder an.' : '') : 'Dieses Schloss meldet nicht, wer aufschließt. Auch Aufschließen von innen schaltet aus.') +
        (nuki && k.aus ? gruppe('Von innen aufschließen', [
          schalter('„Nacht“ ausschalten', k.hand_aus, p + 'hand_aus"'),
          k.hand_aus && zeit('Von', k.hand_von, 'hand_von'), k.hand_aus && zeit('Bis', k.hand_bis, 'hand_bis'),
        ], k.hand_aus ? `Wer zwischen ${E(k.hand_von)} und ${E(k.hand_bis)} Uhr von innen aufschließt, schaltet „Nacht“ aus. Zu anderen Zeiten und in anderen Modi bleibt der Alarm an und du bekommst eine Mitteilung.` : 'Der Alarm bleibt an und du bekommst eine Mitteilung.') : '') +
        (nuki && k.tuer ? gruppe('Beim Gehen', [wahl('Einschalten', k.gehen, [['', 'Aus'], ...Object.entries(MODI)], p + 'gehen"')], 'Knopf am Schloss drücken, hinausgehen, Tür zu. Nach dem Abschließen geht der Alarm an.') : '') +
        gruppe(nuki ? 'Von innen abschließen' : 'Abschließen', [
          schalter('„Nacht“ einschalten', k.nacht, p + 'nacht"'),
          k.nacht && zeit('Von', k.nacht_von, 'nacht_von'), k.nacht && zeit('Bis', k.nacht_bis, 'nacht_bis'),
        ], k.nacht ? `Wer zwischen ${E(k.nacht_von)} und ${E(k.nacht_bis)} Uhr ${nuki ? 'von innen ' : ''}abschließt, schaltet nach einer Minute „Nacht“ ein.` : ''))];
  }

  s_codes() {
    const {personen, einstellungen: {code}} = this.d;
    const stand = p => !p.an ? 'Aus' : p.bis ? (p.bis * 1000 < Date.now() ? 'Abgelaufen' : 'Bis ' + new Date(p.bis * 1000).toLocaleDateString('de-DE', {day: 'numeric', month: 'numeric'})) : '';
    return ['Personen und Codes',
      gruppe('Personen', [...personen.map(p => weiter('person/' + p.id, p.name, stand(p))), weiter('person/neu', 'Person hinzufügen', '')], 'Mitteilungen und Verlauf zeigen, wer geschaltet hat.') +
      gruppe('Code in Home Assistant', [schalter('Beim Ausschalten', code.ausschalten, 'data-pfad="code|ausschalten"'), schalter('Beim Einschalten', code.einschalten, 'data-pfad="code|einschalten"')], personen.length ? 'Apple Home und andere Apps können keinen Code eingeben. Dafür „Beim Ausschalten“ abschalten.' : 'Gilt, sobald eine Person angelegt ist.')];
  }

  s_person(id) {
    const neu = id === 'neu', p = neu ? {name: '', an: true, bis: null, ...this.entwurf} : this.d.personen.find(x => x.id === id);
    if (!p) return null;
    const tag = p.bis ? new Date(p.bis * 1000 - 1000).toLocaleDateString('sv') : '', d = neu ? 'data-entwurf' : 'data-person';
    const begrenzt = neu ? this.entwurf.begrenzt : !!p.bis;
    return [neu ? 'Person hinzufügen' : p.name,
      gruppe('', [
        feld('Name', p.name, 'Erforderlich', `${d}="name"`),
        `<label class="zeile"><span>Code</span><input class="wert" type="password" inputmode="numeric" pattern="[0-9]*" maxlength="6" autocomplete="new-password" placeholder="${neu ? '4 bis 6 Ziffern' : 'Ändern'}" value="${E(neu ? this.entwurf.code : '')}" ${d}="code"></label>`,
      ]) +
      gruppe('', [!neu && schalter('Aktiv', p.an, 'data-tu="aktiv"'), schalter('Zeitlich begrenzt', begrenzt, 'data-tu="begrenzt"'), begrenzt && feld('Gültig bis', neu ? this.entwurf.bis : tag, '', `${d}="bis"`, 'date')], begrenzt ? 'Danach funktioniert der Code nicht mehr.' : 'Der Code gilt unbegrenzt.') +
      (neu ? '<button type="button" class="haupt" data-tu="speichern">Speichern</button>' : gruppe('', [aktion('Person löschen', 'data-tu="loeschen"', 1)]))];
  }

  // ---- Knöpfe

  async t_neu(id) { await this.tu('sensor_neu', {id}); }
  async t_dazu(id) { await this.tu('sensor_neu', {id, modus: this.pfad.at(-1).split('/')[1]}); }
  async t_weg(id) { await this.tu('aendere', {teil: {sensoren: {[id]: null}}}); }
  async t_test() { await this.tu('test', {}); }
  static bis(tag) { return tag ? new Date(tag + 'T23:59:59').getTime() / 1000 + 1 : null; }
  personId() { return this.pfad[this.pfad.length - 1].split('/')[1]; }
  async personFeld(f, w) {
    if (!w && f !== 'name') return;
    await this.tu('person', {id: this.personId(), [f]: f === 'bis' ? Seiten.bis(w) : w});
  }
  async t_aktiv() { const p = this.d.personen.find(x => x.id === this.personId()); await this.tu('person', {id: p.id, an: !p.an}); }
  // Ein leeres Datumsfeld zeigt Safari mit dem heutigen Datum, deshalb gibt es das Feld nur mit Datum
  async t_begrenzt() {
    const woche = new Date(Date.now() + 7 * 864e5).toLocaleDateString('sv'), p = this.d.personen.find(x => x.id === this.personId());
    if (p) return this.tu('person', {id: p.id, bis: p.bis ? null : Seiten.bis(woche)});
    // Was gerade getippt wird, steht noch nicht im Entwurf
    for (const f of this.ort.querySelectorAll('[data-entwurf]')) this.entwurf[f.dataset.entwurf] = f.value;
    this.entwurf.begrenzt = !this.entwurf.begrenzt;
    this.entwurf.bis = woche;
    this.male();
  }
  async t_loeschen() { await this.tu('person_weg', {id: this.personId()}); }
  async t_speichern() {
    const {name, code, begrenzt, bis} = this.entwurf;
    if (!name?.trim()) return this.sage('Es fehlt ein Name.');
    if (begrenzt && !bis) return this.sage('Es fehlt ein Datum.');
    if (await this.tu('person', {name, code: code || '', bis: begrenzt ? Seiten.bis(bis) : null})) this.zurueck();
  }
}
