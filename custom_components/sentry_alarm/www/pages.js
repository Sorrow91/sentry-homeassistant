// Seiten der Alarmanlage. Dieselbe Datei läuft im Panel von Home Assistant und auf der
// Einstellungsseite des Geräts. Sie kennt nur Daten hinein und Befehle hinaus.

const E = t => String(t ?? '').replace(/[&<>"']/g, c => '&#' + c.charCodeAt() + ';');
const PFEIL = '<svg class="pf" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 5l7 7-7 7"/></svg>';
const MODI = {abwesend: 'Abwesend', zuhause: 'Zuhause', nacht: 'Nacht', urlaub: 'Urlaub'}, WIE = ['abwesend', 'zuhause', 'nacht'], NAME_MAX = 12;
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
// Symbole für eigene Modi: Material Design Icons (Apache 2.0). Reihenfolge wie in der Auswahl, dieselben stehen in const.py
export const SYMBOLE = {
  'dog': ['Hund', 'M18,4C16.29,4 15.25,4.33 14.65,4.61C13.88,4.23 13,4 12,4C11,4 10.12,4.23 9.35,4.61C8.75,4.33 7.71,4 6,4C3,4 1,12 1,14C1,14.83 2.32,15.59 4.14,15.9C4.78,18.14 7.8,19.85 11.5,20V15.72C10.91,15.35 10,14.68 10,14C10,13 12,13 12,13C12,13 14,13 14,14C14,14.68 13.09,15.35 12.5,15.72V20C16.2,19.85 19.22,18.14 19.86,15.9C21.68,15.59 23,14.83 23,14C23,12 21,4 18,4M4.15,13.87C3.65,13.75 3.26,13.61 3,13.5C3.25,10.73 5.2,6.4 6.05,6C6.59,6 7,6.06 7.37,6.11C5.27,8.42 4.44,12.04 4.15,13.87M9,12A1,1 0 0,1 8,11C8,10.46 8.45,10 9,10A1,1 0 0,1 10,11C10,11.56 9.55,12 9,12M15,12A1,1 0 0,1 14,11C14,10.46 14.45,10 15,10A1,1 0 0,1 16,11C16,11.56 15.55,12 15,12M19.85,13.87C19.56,12.04 18.73,8.42 16.63,6.11C17,6.06 17.41,6 17.95,6C18.8,6.4 20.75,10.73 21,13.5C20.75,13.61 20.36,13.75 19.85,13.87Z'],
  'cat': ['Katze', 'M12,8L10.67,8.09C9.81,7.07 7.4,4.5 5,4.5C5,4.5 3.03,7.46 4.96,11.41C4.41,12.24 4.07,12.67 4,13.66L2.07,13.95L2.28,14.93L4.04,14.67L4.18,15.38L2.61,16.32L3.08,17.21L4.53,16.32C5.68,18.76 8.59,20 12,20C15.41,20 18.32,18.76 19.47,16.32L20.92,17.21L21.39,16.32L19.82,15.38L19.96,14.67L21.72,14.93L21.93,13.95L20,13.66C19.93,12.67 19.59,12.24 19.04,11.41C20.97,7.46 19,4.5 19,4.5C16.6,4.5 14.19,7.07 13.33,8.09L12,8M9,11A1,1 0 0,1 10,12A1,1 0 0,1 9,13A1,1 0 0,1 8,12A1,1 0 0,1 9,11M15,11A1,1 0 0,1 16,12A1,1 0 0,1 15,13A1,1 0 0,1 14,12A1,1 0 0,1 15,11M11,14H13L12.3,15.39C12.5,16.03 13.06,16.5 13.75,16.5A1.5,1.5 0 0,0 15.25,15H15.75A2,2 0 0,1 13.75,17C13,17 12.35,16.59 12,16V16H12C11.65,16.59 11,17 10.25,17A2,2 0 0,1 8.25,15H8.75A1.5,1.5 0 0,0 10.25,16.5C10.94,16.5 11.5,16.03 11.7,15.39L11,14Z'],
  'baby-carriage': ['Baby', 'M13,2V10H21A8,8 0 0,0 13,2M19.32,15.89C20.37,14.54 21,12.84 21,11H6.44L5.5,9H2V11H4.22C4.22,11 6.11,15.07 6.34,15.42C5.24,16 4.5,17.17 4.5,18.5A3.5,3.5 0 0,0 8,22C9.76,22 11.22,20.7 11.46,19H13.54C13.78,20.7 15.24,22 17,22A3.5,3.5 0 0,0 20.5,18.5C20.5,17.46 20.04,16.53 19.32,15.89M8,20A1.5,1.5 0 0,1 6.5,18.5A1.5,1.5 0 0,1 8,17A1.5,1.5 0 0,1 9.5,18.5A1.5,1.5 0 0,1 8,20M17,20A1.5,1.5 0 0,1 15.5,18.5A1.5,1.5 0 0,1 17,17A1.5,1.5 0 0,1 18.5,18.5A1.5,1.5 0 0,1 17,20Z'],
  'account-group': ['Familie', 'M12,5.5A3.5,3.5 0 0,1 15.5,9A3.5,3.5 0 0,1 12,12.5A3.5,3.5 0 0,1 8.5,9A3.5,3.5 0 0,1 12,5.5M5,8C5.56,8 6.08,8.15 6.53,8.42C6.38,9.85 6.8,11.27 7.66,12.38C7.16,13.34 6.16,14 5,14A3,3 0 0,1 2,11A3,3 0 0,1 5,8M19,8A3,3 0 0,1 22,11A3,3 0 0,1 19,14C17.84,14 16.84,13.34 16.34,12.38C17.2,11.27 17.62,9.85 17.47,8.42C17.92,8.15 18.44,8 19,8M5.5,18.25C5.5,16.18 8.41,14.5 12,14.5C15.59,14.5 18.5,16.18 18.5,18.25V20H5.5V18.25M0,20V18.5C0,17.11 1.89,15.94 4.45,15.6C3.86,16.28 3.5,17.22 3.5,18.25V20H0M24,20H20.5V18.25C20.5,17.22 20.14,16.28 19.55,15.6C22.11,15.94 24,17.11 24,18.5V20Z'],
  'human-cane': ['Großeltern', 'M18 12.24V22H17.06V12.24C17.06 12.09 17 12 16.93 11.89C16.84 11.8 16.74 11.76 16.62 11.76C16.47 11.76 16.36 11.8 16.27 11.89C16.18 12 16.14 12.1 16.14 12.24V13.16H15.23V12.5C14.53 12.33 13.9 12.04 13.35 11.63C12.8 11.22 12.34 10.74 11.96 10.19L11.61 11.39C11.5 11.81 11.5 12.24 11.5 12.68L11.5 13L11.5 13.33L13.35 15.94V22H11.5V17.34L9.82 15L9.65 18.25L6.86 22L5.38 20.87L7.77 17.64V12.68C7.77 12.15 7.82 11.63 7.91 11.11L8.25 9.54L6.86 10.32V13.63H5V9.23L10 6.4C10.29 6.26 10.59 6.18 10.91 6.18C11.23 6.18 11.54 6.27 11.83 6.44C12.15 6.62 12.39 6.88 12.57 7.23L13.31 8.8C13.6 9.38 14.04 9.87 14.64 10.26C15.23 10.65 15.89 10.85 16.62 10.85C17 10.85 17.32 11 17.6 11.24C17.88 11.5 18 11.83 18 12.24M12 2C13.11 2 14 2.9 14 4C14 5.11 13.11 6 12 6C10.9 6 10 5.11 10 4C10 2.9 10.9 2 12 2Z'],
  'broom': ['Putzhilfe', 'M19.36,2.72L20.78,4.14L15.06,9.85C16.13,11.39 16.28,13.24 15.38,14.44L9.06,8.12C10.26,7.22 12.11,7.37 13.65,8.44L19.36,2.72M5.93,17.57C3.92,15.56 2.69,13.16 2.35,10.92L7.23,8.83L14.67,16.27L12.58,21.15C10.34,20.81 7.94,19.58 5.93,17.57Z'],
  'hammer-wrench': ['Handwerker', 'M13.78 15.3L19.78 21.3L21.89 19.14L15.89 13.14L13.78 15.3M17.5 10.1C17.11 10.1 16.69 10.05 16.36 9.91L4.97 21.25L2.86 19.14L10.27 11.74L8.5 9.96L7.78 10.66L6.33 9.25V12.11L5.63 12.81L2.11 9.25L2.81 8.55H5.62L4.22 7.14L7.78 3.58C8.95 2.41 10.83 2.41 12 3.58L9.89 5.74L11.3 7.14L10.59 7.85L12.38 9.63L14.2 7.75C14.06 7.42 14 7 14 6.63C14 4.66 15.56 3.11 17.5 3.11C18.09 3.11 18.61 3.25 19.08 3.53L16.41 6.2L17.91 7.7L20.58 5.03C20.86 5.5 21 6 21 6.63C21 8.55 19.45 10.1 17.5 10.1Z'],
  'laptop': ['Homeoffice', 'M4,6H20V16H4M20,18A2,2 0 0,0 22,16V6C22,4.89 21.1,4 20,4H4C2.89,4 2,4.89 2,6V16A2,2 0 0,0 4,18H0V20H24V18H20Z'],
  'school': ['Schule', 'M12,3L1,9L12,15L21,10.09V17H23V9M5,13.18V17.18L12,21L19,17.18V13.18L12,17L5,13.18Z'],
  'bed': ['Schlafen', 'M19,7H11V14H3V5H1V20H3V17H21V20H23V11A4,4 0 0,0 19,7M7,13A3,3 0 0,0 10,10A3,3 0 0,0 7,7A3,3 0 0,0 4,10A3,3 0 0,0 7,13Z'],
  'sofa': ['Sofa', 'M12.5 7C12.5 5.89 13.39 5 14.5 5H18C19.1 5 20 5.9 20 7V9.16C18.84 9.57 18 10.67 18 11.97V14H12.5V7M6 11.96V14H11.5V7C11.5 5.89 10.61 5 9.5 5H6C4.9 5 4 5.9 4 7V9.15C5.16 9.56 6 10.67 6 11.96M20.66 10.03C19.68 10.19 19 11.12 19 12.12V15H5V12C5 10.9 4.11 10 3 10S1 10.9 1 12V17C1 18.1 1.9 19 3 19V21H5V19H19V21H21V19C22.1 19 23 18.1 23 17V12C23 10.79 21.91 9.82 20.66 10.03Z'],
  'television': ['Fernsehen', 'M21,17H3V5H21M21,3H3A2,2 0 0,0 1,5V17A2,2 0 0,0 3,19H8V21H16V19H21A2,2 0 0,0 23,17V5A2,2 0 0,0 21,3Z'],
  'silverware-fork-knife': ['Essen', 'M11,9H9V2H7V9H5V2H3V9C3,11.12 4.66,12.84 6.75,12.97V22H9.25V12.97C11.34,12.84 13,11.12 13,9V2H11V9M16,6V14H18.5V22H21V2C18.24,2 16,4.24 16,6Z'],
  'party-popper': ['Party', 'M14.53 1.45L13.45 2.53L15.05 4.13C15.27 4.38 15.38 4.67 15.38 5S15.27 5.64 15.05 5.86L11.5 9.47L12.5 10.55L16.13 6.94C16.66 6.35 16.92 5.7 16.92 5C16.92 4.3 16.66 3.64 16.13 3.05L14.53 1.45M10.55 3.47L9.47 4.55L10.08 5.11C10.3 5.33 10.41 5.63 10.41 6S10.3 6.67 10.08 6.89L9.47 7.45L10.55 8.53L11.11 7.92C11.64 7.33 11.91 6.69 11.91 6C11.91 5.28 11.64 4.63 11.11 4.03L10.55 3.47M21 5.06C20.31 5.06 19.67 5.33 19.08 5.86L13.45 11.5L14.53 12.5L20.11 6.94C20.36 6.69 20.66 6.56 21 6.56S21.64 6.69 21.89 6.94L22.5 7.55L23.53 6.47L22.97 5.86C22.38 5.33 21.72 5.06 21 5.06M7 8L2 22L16 17L7 8M19 11.06C18.3 11.06 17.66 11.33 17.06 11.86L15.47 13.45L16.55 14.53L18.14 12.94C18.39 12.69 18.67 12.56 19 12.56C19.33 12.56 19.63 12.69 19.88 12.94L21.5 14.53L22.55 13.5L20.95 11.86C20.36 11.33 19.7 11.06 19 11.06Z'],
  'grill': ['Grillen', 'M8.06,2C7.88,3.17 8.17,4.16 8.95,4.97C9.45,5.47 9.61,6.14 9.42,7H10.41C10.53,6.45 10.55,6 10.45,5.55C10.36,5.13 10.05,4.63 9.5,4.03C9.05,3.47 8.89,2.8 9.05,2H8.06M10.55,2C10.36,3.17 10.66,4.16 11.44,4.97C11.94,5.47 12.09,6.14 11.91,7H12.89C13,6.45 13.03,6 12.94,5.55C12.84,5.13 12.53,4.63 12,4.03C11.53,3.47 11.38,2.8 11.53,2H10.55M13.08,2C12.89,3.17 13.19,4.16 13.97,4.97C14.47,5.47 14.61,6.14 14.39,7H15.42C15.55,6.45 15.56,6 15.47,5.55C15.38,5.13 15.06,4.63 14.53,4.03C14.06,3.47 13.91,2.8 14.06,2H13.08M5,8C5,9.42 5.39,10.7 6.14,11.84C6.87,12.96 7.91,13.85 9.14,14.39L5.16,20.44C5.06,20.56 5,20.75 5,21C5,21.41 5.16,21.69 5.44,21.84C5.56,21.94 5.75,22 6,22C6.41,22 6.69,21.84 6.84,21.56L7.83,19.97H14.2C14.41,20.55 14.79,21.05 15.28,21.42C15.78,21.8 16.36,22 17,22C17.83,22 18.53,21.69 19.13,21.09C19.72,20.5 20,19.8 20,19C20,18.17 19.72,17.47 19.13,16.88C18.53,16.28 17.83,16 17,16C16.36,16 15.78,16.17 15.28,16.55C14.78,16.92 14.42,17.41 14.2,18H9.14L11.11,14.95C11.27,15 11.56,15 12,15C12.44,15 12.73,15 12.89,14.95L13.88,16.5C14.29,15.96 14.84,15.54 15.47,15.28L14.91,14.39C16.03,13.89 17,13 17.79,11.77C18.59,10.5 19,9.27 19,8H5M17,18C17.3,18 17.53,18.09 17.72,18.28C17.91,18.47 18,18.72 18,19C18,19.27 17.91,19.5 17.72,19.71C17.54,19.91 17.28,20 17,20C16.74,20 16.5,19.91 16.29,19.71C16.09,19.5 16,19.26 16,19C16,18.7 16.09,18.47 16.29,18.28C16.5,18.09 16.73,18 17,18Z'],
  'flower': ['Garten', 'M3,13A9,9 0 0,0 12,22C12,17 7.97,13 3,13M12,5.5A2.5,2.5 0 0,1 14.5,8A2.5,2.5 0 0,1 12,10.5A2.5,2.5 0 0,1 9.5,8A2.5,2.5 0 0,1 12,5.5M5.6,10.25A2.5,2.5 0 0,0 8.1,12.75C8.63,12.75 9.12,12.58 9.5,12.31C9.5,12.37 9.5,12.43 9.5,12.5A2.5,2.5 0 0,0 12,15A2.5,2.5 0 0,0 14.5,12.5C14.5,12.43 14.5,12.37 14.5,12.31C14.88,12.58 15.37,12.75 15.9,12.75C17.28,12.75 18.4,11.63 18.4,10.25C18.4,9.25 17.81,8.4 16.97,8C17.81,7.6 18.4,6.74 18.4,5.75C18.4,4.37 17.28,3.25 15.9,3.25C15.37,3.25 14.88,3.41 14.5,3.69C14.5,3.63 14.5,3.56 14.5,3.5A2.5,2.5 0 0,0 12,1A2.5,2.5 0 0,0 9.5,3.5C9.5,3.56 9.5,3.63 9.5,3.69C9.12,3.41 8.63,3.25 8.1,3.25A2.5,2.5 0 0,0 5.6,5.75C5.6,6.74 6.19,7.6 7.03,8C6.19,8.4 5.6,9.25 5.6,10.25M12,22A9,9 0 0,0 21,13C16,13 12,17 12,22Z'],
  'pool': ['Pool', 'M2,15C3.67,14.25 5.33,13.5 7,13.17V5A3,3 0 0,1 10,2C11.31,2 12.42,2.83 12.83,4H10A1,1 0 0,0 9,5V6H14V5A3,3 0 0,1 17,2C18.31,2 19.42,2.83 19.83,4H17A1,1 0 0,0 16,5V14.94C18,14.62 20,13 22,13V15C19.78,15 17.56,17 15.33,17C13.11,17 10.89,15 8.67,15C6.44,15 4.22,16 2,17V15M14,8H9V10H14V8M14,12H9V13C10.67,13.16 12.33,14.31 14,14.79V12M2,19C4.22,18 6.44,17 8.67,17C10.89,17 13.11,19 15.33,19C17.56,19 19.78,17 22,17V19C19.78,19 17.56,21 15.33,21C13.11,21 10.89,19 8.67,19C6.44,19 4.22,20 2,21V19Z'],
  'white-balance-sunny': ['Sonne', 'M3.55 19.09L4.96 20.5L6.76 18.71L5.34 17.29M12 6C8.69 6 6 8.69 6 12S8.69 18 12 18 18 15.31 18 12C18 8.68 15.31 6 12 6M20 13H23V11H20M17.24 18.71L19.04 20.5L20.45 19.09L18.66 17.29M20.45 5L19.04 3.6L17.24 5.39L18.66 6.81M13 1H11V4H13M6.76 5.39L4.96 3.6L3.55 5L5.34 6.81L6.76 5.39M1 13H4V11H1M13 20H11V23H13'],
  'dumbbell': ['Sport', 'M20.57,14.86L22,13.43L20.57,12L17,15.57L8.43,7L12,3.43L10.57,2L9.14,3.43L7.71,2L5.57,4.14L4.14,2.71L2.71,4.14L4.14,5.57L2,7.71L3.43,9.14L2,10.57L3.43,12L7,8.43L15.57,17L12,20.57L13.43,22L14.86,20.57L16.29,22L18.43,19.86L19.86,21.29L21.29,19.86L19.86,18.43L22,16.29L20.57,14.86Z'],
  'run': ['Joggen', 'M13.5,5.5C14.59,5.5 15.5,4.58 15.5,3.5C15.5,2.38 14.59,1.5 13.5,1.5C12.39,1.5 11.5,2.38 11.5,3.5C11.5,4.58 12.39,5.5 13.5,5.5M9.89,19.38L10.89,15L13,17V23H15V15.5L12.89,13.5L13.5,10.5C14.79,12 16.79,13 19,13V11C17.09,11 15.5,10 14.69,8.58L13.69,7C13.29,6.38 12.69,6 12,6C11.69,6 11.5,6.08 11.19,6.08L6,8.28V13H8V9.58L9.79,8.88L8.19,17L3.29,16L2.89,18L9.89,19.38Z'],
  'car': ['Auto', 'M5,11L6.5,6.5H17.5L19,11M17.5,16A1.5,1.5 0 0,1 16,14.5A1.5,1.5 0 0,1 17.5,13A1.5,1.5 0 0,1 19,14.5A1.5,1.5 0 0,1 17.5,16M6.5,16A1.5,1.5 0 0,1 5,14.5A1.5,1.5 0 0,1 6.5,13A1.5,1.5 0 0,1 8,14.5A1.5,1.5 0 0,1 6.5,16M18.92,6C18.72,5.42 18.16,5 17.5,5H6.5C5.84,5 5.28,5.42 5.08,6L3,12V20A1,1 0 0,0 4,21H5A1,1 0 0,0 6,20V19H18V20A1,1 0 0,0 19,21H20A1,1 0 0,0 21,20V12L18.92,6Z'],
  'key': ['Schlüssel', 'M7 14C5.9 14 5 13.1 5 12S5.9 10 7 10 9 10.9 9 12 8.1 14 7 14M12.6 10C11.8 7.7 9.6 6 7 6C3.7 6 1 8.7 1 12S3.7 18 7 18C9.6 18 11.8 16.3 12.6 14H16V18H20V14H23V10H12.6Z'],
  'heart': ['Herz', 'M12,21.35L10.55,20.03C5.4,15.36 2,12.27 2,8.5C2,5.41 4.42,3 7.5,3C9.24,3 10.91,3.81 12,5.08C13.09,3.81 14.76,3 16.5,3C19.58,3 22,5.41 22,8.5C22,12.27 18.6,15.36 13.45,20.03L12,21.35Z'],
  'star': ['Stern', 'M12,17.27L18.18,21L16.54,13.97L22,9.24L14.81,8.62L12,2L9.19,8.62L2,9.24L7.45,13.97L5.82,21L12,17.27Z'],
};
// Farben des LED-Rings, gerechnet wie ringfarbe() in der Firmware: 0 bis 179 ist der Farbkreis in Stufen von 2 Grad ab Rot, 180 ist Weiß
export const FARBEN = [['Rot', 0], ['Orange', 12], ['Gelb', 21], ['Türkis', 88], ['Blau', 113], ['Violett', 133], ['Pink', 167], ['Weiß', 180]];
export const ringfarbe = w => {
  const c = w < 180 ? [0, 1, 2].map(i => { const x = Math.abs(w / 30 - 2 * i); return Math.max(0, Math.min(1, 2 - Math.min(x, 6 - x))); }) : [1, .863, .667], k = Math.min(1, 1.5 / (c[0] + c[1] + c[2]));
  return c.map(x => x * k);
};
// So sieht das Licht auf einem Bildschirm etwa aus
export const tupfer = w => w > 179 ? '#fff' : 'rgb(' + ringfarbe(w).map(x => Math.round(45 + 205 * Math.sqrt(x))) + ')';
// So zeigt es auch das Schloss am Display
export const schlossfarbe = w => w ? tupfer(w) : '#ff453a';
// Hintergrund des Farbbalkens, passend zum Knopf darauf
export const FARBVERLAUF = `linear-gradient(90deg,${Array.from({length: 25}, (_, i) => `${tupfer(i * 7.5 % 180)} calc(26px + (100% - 52px)*${i / 24})`)})`;
// Wer Grün wählt, kann den Modus mit „Alarm aus“ verwechseln
export const GRUENLICH = w => w > 34 && w < 81 ? 'Grün ist das Schloss auch bei ausgeschaltetem Alarm.' : '';
const symbol = (n, g) => `<svg class="sym" style="width:${g}px;height:${g}px;flex:none;fill:currentColor;stroke:none" viewBox="0 0 24 24" aria-hidden="true"><path d="${SYMBOLE[n]?.[1] || ''}"/></svg>`;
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
    // Ziehen am Farbbalken. Neu gezeichnet wird dabei nicht, sonst reißt die Bewegung ab
    const ton = e => {
      const r = this.balken.getBoundingClientRect();
      this.farbig(Math.round(Math.max(0, Math.min(1, (e.clientX - r.left - 26) / (r.width - 52))) * 179));
    };
    wohin.addEventListener('pointerdown', e => {
      if (!(this.balken = e.target.closest('.farbbalken[data-farbe]'))) return;
      this.balken.setPointerCapture(e.pointerId);
      ton(e);
    });
    wohin.addEventListener('pointermove', e => { if (this.balken) ton(e); });
    for (const was of ['pointerup', 'pointercancel']) wohin.addEventListener(was, () => { this.balken = null; });
    wohin.addEventListener('input', e => { if (e.target.matches('.farbbalken[data-farbe] input')) this.farbig(+e.target.value); });
    wohin.addEventListener('input', e => { if ('zaehlt' in e.target.dataset) e.target.parentNode.querySelector('.zahl').textContent = `${e.target.value.length} / ${NAME_MAX}`; });
  }

  zeige(daten) {
    if (this.laufend) return;
    this.d = this.sicher = daten;
    if (!this.balken && !this.ort.contains(this.tippt())) this.male();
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

  ersetze(seite) {
    this.pfad[this.pfad.length - 1] = seite;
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

  // Was gerade getippt wird, steht noch nicht im Entwurf
  merke() { for (const f of this.ort.querySelectorAll('[data-entwurf]')) this.entwurf[f.dataset.entwurf] = f.value; }

  // Die festen Modi und danach die eigenen
  get modi() { return {...MODI, ...Object.fromEntries(Object.entries(this.d.einstellungen.modi).filter(([, k]) => k.name).map(([m, k]) => [m, k.name]))}; }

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
    else if (entwurf) {
      this.entwurf[entwurf] = w;
      if ('neu' in e.target.dataset) { this.merke(); this.male(); }
    }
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
      gruppe('Modi', Object.keys(this.modi).map(m => weiter('modus/' + m, this.modi[m], zeiten(e.modi[m]))).concat(
        Object.values(e.modi).filter(k => k.name).length < (this.d.eigene_hoechstens || 0) ? weiter('eigen/neu', 'Eigenen Modus hinzufügen', '').replace('weiter', 'weiter blau') : [])) +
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
    if (!k) return null;
    const zeiten = w => [...new Set([0, 10, 15, 20, 30, 45, 60, 90, 120, 180, 240, w])].sort((a, b) => a - b).map(s => [s, dauer(s)]);
    const alle = Object.entries(e.sensoren).filter(([, s]) => s.an), da = JE_MODUS.flatMap(([, arten]) => alle.filter(([, s]) => arten.includes(s.art) && s.modi.includes(m)));
    const zeile = ([n, s]) => {
      const x = sensoren[n], name = x.name + (s.art === 'bewegung' && !/beweg|melder|präsenz/i.test(x.name) ? ' (Bewegung)' : ''), offen = x.lage === 'offen';
      return `<div class="zeile mit"><button type="button" class="rund" aria-label="${E(name)} entfernen" data-pfad="sensoren|${E(n)}|modi" data-wert="${m}">${kreis()}</button>` +
        `<button type="button" class="auf" data-seite="sensor/${E(n)}"><span>${E(name)}</span><output>${x.lage === 'unklar' ? 'Nicht erreichbar' : s.art === 'bewegung' ? (offen ? 'Erkannt' : '') : offen ? 'Offen' : 'Zu'}</output>${PFEIL}</button></div>`;
    };
    return [this.modi[m],
      (k.name ? gruppe('', [`<button type="button" class="zeile weiter" data-seite="eigen/${E(m)}"><span>Name und Symbol</span><output style="display:flex;align-items:center;gap:8px">${symbol(k.symbol, 24)}${E(k.name)}</output>${PFEIL}</button>`]) : '') +
      gruppe('', [
        schalter('Verfügbar', k.an, `data-pfad="modi|${m}|an"`),
        k.an && wahl('Zeit zum Rausgehen', k.gehen, zeiten(k.gehen), `data-zahl data-pfad="modi|${m}|gehen"`),
        k.an && wahl('Zeit zum Ausschalten', k.kommen, zeiten(k.kommen), `data-zahl data-pfad="modi|${m}|kommen"`),
      ]) +
      (k.an && this.d.licht ? gruppe('', [weiter('licht/' + m, 'Licht', this.lichtkurz(m))]) : '') +
      (k.an ? gruppe('Überwacht', [...da.map(zeile), weiter('dazu/' + m, 'Geräte hinzufügen', '').replace('weiter', 'weiter blau')], alle.some(([, s]) => IMMER.includes(s.art)) ? 'Rauch, Wasser, Gas und Manipulation werden immer überwacht.' : '') : '') +
      (k.name ? gruppe('', [aktion('Modus löschen', 'data-tu="modusweg"', 1)]) : '')];
  }

  // ---- Licht je Modus. In den Einstellungen steht es nur, wenn etwas eingestellt ist

  licht(m) { return {...this.d.licht[m], ...this.d.einstellungen.modi[m].licht}; }

  lichtkurz(m) {
    const {aus, bis_auf: l, dunkel} = this.licht(m);
    return l.length && dunkel === 'wechsel' ? 'Abwechselnd' : aus ? 'Alle aus' + (l.length ? ' bis auf ' + l.length : '') : l.length && dunkel === 'an' ? 'An bei Dunkelheit' : 'Nicht schalten';
  }

  s_licht(m) {
    if (!this.d.einstellungen.modi[m] || !this.d.licht) return null;
    const {aus, bis_auf: l, dunkel, bis} = this.licht(m), p = `data-pfad="modi|${m}|licht|`, name = n => this.d.auswahl.lichter.find(x => x.id === n)?.name || n;
    const satz = {
      nichts: aus ? 'Sie bleiben, wie sie sind.' : '',
      an: 'Von Sonnenuntergang bis Sonnenaufgang. Wird es erst später dunkel, gehen sie dann an.',
      wechsel: `Ab Sonnenuntergang ist immer ein anderes Licht an, unterschiedlich lange, bis ${bis} Uhr. Sonst sind sie aus. So wirkt das Zuhause bewohnt.`,
    };
    return ['Licht',
      gruppe('', [schalter('Alle Lichter ausschalten', aus, p + 'aus"')], 'Sobald der Modus an ist. Wird der Alarm ausgeschaltet, bleibt das Licht, wie es gerade ist.') +
      gruppe(aus ? 'Bis auf' : 'Ausgewählte Lichter', [...l.map(n => `<div class="zeile mit"><button type="button" class="rund" aria-label="${E(name(n))} entfernen" data-tu="lichtwahl" data-wert="${E(n)}">${kreis()}</button><span>${E(name(n))}</span></div>`),
        weiter('lichtdazu/' + m, 'Lichter hinzufügen', '').replace('weiter', 'weiter blau')]) +
      (l.length ? gruppe('Diese Lichter', [wahl('Wenn es dunkel ist', dunkel, [['nichts', 'Nicht schalten'], ['an', 'Einschalten'], ['wechsel', 'Abwechselnd an']], p + 'dunkel"'), dunkel === 'wechsel' && feld('Bis', bis, '', p + 'bis"', 'time')], satz[dunkel]) : '') +
      gruppe('', [weiter('lichtnie', 'Nie schalten', this.d.einstellungen.licht.nie.length || '')], 'Gilt für alle Modi, zum Beispiel für Anzeigen an Geräten.')];
  }

  s_lichtdazu(m) {
    if (!this.d.einstellungen.modi[m] || !this.d.licht) return null;
    const {bis_auf: l} = this.licht(m), {nie} = this.d.einstellungen.licht;
    return ['Lichter hinzufügen', gruppe('', this.d.auswahl.lichter.filter(x => !l.includes(x.id) && !nie.includes(x.id)).map(x => `<button type="button" class="zeile mit" data-tu="lichtwahl" data-wert="${E(x.id)}"><span class="rund">${kreis(1)}</span><span>${E(x.name)}</span></button>`)) || '<p class="fuss">Keine weiteren Lichter gefunden.</p>'];
  }

  async t_lichtwahl(n) {
    const m = this.pfad.at(-1).split('/')[1], {bis_auf: l} = this.licht(m);
    await this.setze(`modi|${m}|licht|bis_auf`, l.includes(n) ? l.filter(x => x !== n) : [...l, n]);
  }

  s_lichtnie() {
    const {einstellungen: {licht}, auswahl: a} = this.d;
    return ['Nie schalten', gruppe('', a.lichter.map(x => schalter(x.name, licht.nie.includes(x.id), `data-pfad="licht|nie" data-wert="${E(x.id)}"`)), 'Sentry lässt diese Lichter bei jedem Modus in Ruhe. Was unter „Bei Alarm“ ausgewählt ist, geht trotzdem an.')];
  }

  // Eigenen Modus anlegen oder umbenennen
  s_eigen(m) {
    const neu = m === 'neu', alt = this.d.einstellungen.modi[m], an = WIE.filter(w => this.d.einstellungen.modi[w].an);
    if (!neu && !alt) return null;
    const x = {symbol: '', wie: an[0] || 'abwesend', name: '', ...alt, ...this.entwurf}, wie = [...new Set([...an, x.wie])];
    const zuAlt = (this.d.geraete || []).find(g => g.fuer_eigene);
    return [neu ? 'Eigener Modus' : 'Name und Symbol',
      gruppe('', [`<label class="zeile"><span>Name</span><input class="wert" type="text" value="${E(x.name)}" placeholder="Erforderlich" autocomplete="off" maxlength="${NAME_MAX}" data-entwurf="name" data-zaehlt><small class="zahl" style="flex:none;color:var(--leise)">${x.name.length} / ${NAME_MAX}</small></label>`]) +
      `<div class="gruppe"><h2>Symbol</h2><div class="karte" role="group" aria-label="Symbol" style="display:grid;grid-template-columns:repeat(6,1fr);gap:6px;padding:12px">${Object.entries(SYMBOLE).map(([n, [titel]]) => `<button type="button" aria-label="${titel}" aria-pressed="${n === x.symbol}" data-tu="symbol" data-wert="${n}" style="display:grid;place-items:center;aspect-ratio:1;border-radius:12px;${n === x.symbol ? 'background:var(--voll);color:var(--aufvoll)' : ''}">${symbol(n, 28)}</button>`).join('')}</div></div>` +
      gruppe('', [wahl('Ähnlich wie', x.wie, wie.map(w => [w, MODI[w]]), 'data-entwurf="wie" data-neu')], (neu ? 'Übernimmt Sensoren und Zeiten, danach frei änderbar. ' : 'Sensoren und Zeiten bleiben, wie sie sind. ') + `Apple Home zeigt den Modus als „${MODI[x.wie]}“${this.d.ringfarbe ? '' : ', der LED-Ring nimmt dessen Farbe'}.` + (zuAlt ? ` Am Display von Sentry erscheint er ab Firmware ${zuAlt.fuer_eigene}.` : '')) +
      (this.d.ringfarbe ? this.farbwahl(x.farbe ?? null, x.wie, !zuAlt && (this.d.geraete || []).find(g => g.fuer_farbe)) : '') +
      `<button type="button" class="haupt" data-tu="modus" data-wert="${E(m)}">${neu ? 'Hinzufügen' : 'Sichern'}</button>`];
  }

  s_dazu(m) {
    const {einstellungen: e, sensoren, auswahl} = this.d;
    if (!e.modi[m]) return null;
    const dazu = (name, daten) => `<button type="button" class="zeile mit" ${daten}><span class="rund">${kreis(1)}</span><span>${E(name)}</span></button>`;
    const fehlt = arten => Object.entries(e.sensoren).filter(([, s]) => s.an && arten.includes(s.art) && !s.modi.includes(m));
    return ['Geräte hinzufügen', (JE_MODUS.map(([t, arten]) => gruppe(t, fehlt(arten).map(([n]) => dazu(sensoren[n].name, `data-pfad="sensoren|${E(n)}|modi" data-wert="${m}"`)))).join('') +
      gruppe('Noch nicht in Sentry', auswahl.sensoren.filter(s => !IMMER.includes(s.art)).map(s => dazu(s.name, `data-tu="dazu" data-wert="${E(s.id)}"`)), `Kommen auch unter „Sensoren“ dazu und werden zuerst nur bei „${this.modi[m]}“ überwacht.`)) || '<p class="fuss">Keine weiteren Geräte gefunden.</p>'];
  }

  s_sensoren() {
    const {einstellungen: e, sensoren, auswahl} = this.d;
    const lage = (n, s) => sensoren[n].stoerung === 'batterie' ? 'Batterie leer' : sensoren[n].lage === 'unklar' ? 'Nicht erreichbar' : !s.an ? 'Aus' : ['fenster', 'tuer', 'sonstige'].includes(s.art) ? (sensoren[n].lage === 'offen' ? 'Offen' : 'Zu') : sensoren[n].lage === 'offen' ? 'Erkannt' : '';
    const da = Object.keys(this.modi).filter(m => e.modi[m].an);
    const wann = s => !s.an ? '' : IMMER.includes(s.art) ? 'Immer' : da.every(m => s.modi.includes(m)) ? 'Alle Modi' : da.filter(m => s.modi.includes(m)).map(m => this.modi[m]).join(', ') || 'Kein Modus';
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
      (!s.an ? '' : immer ? gruppe('', [text('Überwacht bei', 'Immer')], 'Auch bei ausgeschaltetem Alarm.') : gruppe('Überwacht bei', Object.keys(this.modi).filter(m => this.d.einstellungen.modi[m].an).map(m => schalter(this.modi[m], s.modi.includes(m), `data-pfad="${p}|modi" data-wert="${m}"`))) +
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
        (nuki && k.tuer ? gruppe('Beim Gehen', [wahl('Einschalten', k.gehen, [['', 'Aus'], ...Object.entries(this.modi)], p + 'gehen"')], 'Knopf am Schloss drücken, hinausgehen, Tür zu. Nach dem Abschließen geht der Alarm an.') : '') +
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

  // Ältere Integrationen kennen keine eigene Farbe, dann fehlt „ringfarbe“ in den Daten
  farbwahl(w, wie, zuAlt) {
    const an = w !== null, ab = zuAlt ? ` Am Sentry ab Firmware ${zuAlt.fuer_farbe}.` : '';
    return `<div class="gruppe"><div class="karte">${schalter('Eigene Ringfarbe', an, 'data-tu="farbean"')}${an ? `<div class="farben" role="group" aria-label="Farbe">${FARBEN.map(([n, x]) => `<button type="button" aria-pressed="${x === w}" data-tu="farbe" data-wert="${x}"><i style="--f:${tupfer(x)}"></i>${n}</button>`).join('')}</div>` +
      `<div class="farbbalken" data-farbe style="margin:2px 16px 16px;background:${FARBVERLAUF};--f:${tupfer(w)};--p:${w / 179}"><i${w > 179 ? ' hidden' : ''}></i><input type="range" min="0" max="179" value="${w}" aria-label="Farbton"></div>` : ''}</div>` +
      `<p class="fuss" data-gruen>${an ? this.farbtext(w) : `Der LED-Ring nimmt die Farbe von „${MODI[wie]}“.`}</p>${ab && an ? `<p class="fuss">${ab.trim()}</p>` : ''}</div>`;
  }
  farbtext(w) { return GRUENLICH(w) || 'Gilt für den LED-Ring, das Schloss am Display und die Karte.'; }
  farbig(w) {
    const b = this.ort.querySelector('.farbbalken[data-farbe]');
    this.entwurf.farbe = w;
    b.style.setProperty('--f', tupfer(w));
    b.style.setProperty('--p', w / 179);
    b.querySelector('i').hidden = w > 179;
    b.querySelector('input').value = w;
    for (const k of this.ort.querySelectorAll('[data-tu=farbe]')) k.setAttribute('aria-pressed', +k.dataset.wert === w);
    this.ort.querySelector('[data-gruen]').textContent = this.farbtext(w);
  }
  t_farbe(w) { this.farbig(+w); }
  t_farbean(_, k) {
    this.merke();
    this.entwurf.farbe = k.getAttribute('aria-checked') === 'true' ? null : 113;
    this.male();
    this.ort.querySelector('[data-tu=farbean]').focus({preventScroll: true});
  }

  async t_neu(id) { await this.tu('sensor_neu', {id}); }
  async t_dazu(id) { await this.tu('sensor_neu', {id, modus: this.pfad.at(-1).split('/')[1]}); }
  async t_weg(id) { await this.tu('aendere', {teil: {sensoren: {[id]: null}}}); }
  t_symbol(n) {
    this.merke();
    this.entwurf.symbol = n;
    this.male();
    this.ort.querySelector(`[data-wert="${n}"]`)?.focus({preventScroll: true});
  }
  async t_modus(id) {
    this.merke();
    const alt = this.d.einstellungen.modi[id], {name, wie, symbol = alt?.symbol, farbe} = this.entwurf;
    if (!name?.trim()) return this.sage('Es fehlt ein Name.');
    if (!symbol) return this.sage('Es fehlt ein Symbol.');
    const r = await this.tu('modus', {...(alt && {id}), name, symbol, wie, ...(farbe !== undefined && {farbe})});
    if (!r) return;
    if (alt) return this.zurueck();
    // Gleich zu den Sensoren, zurück geht es dann zur Übersicht der Modi
    this.ersetze('modus/' + r.id);
  }
  async t_modusweg() { await this.tu('modus_weg', {id: this.pfad.at(-1).split('/')[1]}); }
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
    this.merke();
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
