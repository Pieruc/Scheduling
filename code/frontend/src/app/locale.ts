import { addLocale } from 'primereact/api'
import { applyLang } from '@/i18n/core'

/**
 * Testi dei componenti PrimeReact (calendari, selezioni, conferme): l'inglese è già in
 * PrimeReact, l'italiano lo aggiungiamo qui. Poi si applica la lingua scelta.
 */
export function setupLocales() {
  addLocale('it', {
    firstDayOfWeek: 1,
    dayNames: ['domenica', 'lunedì', 'martedì', 'mercoledì', 'giovedì', 'venerdì', 'sabato'],
    dayNamesShort: ['dom', 'lun', 'mar', 'mer', 'gio', 'ven', 'sab'],
    dayNamesMin: ['D', 'L', 'M', 'M', 'G', 'V', 'S'],
    monthNames: [
      'gennaio',
      'febbraio',
      'marzo',
      'aprile',
      'maggio',
      'giugno',
      'luglio',
      'agosto',
      'settembre',
      'ottobre',
      'novembre',
      'dicembre',
    ],
    monthNamesShort: [
      'gen',
      'feb',
      'mar',
      'apr',
      'mag',
      'giu',
      'lug',
      'ago',
      'set',
      'ott',
      'nov',
      'dic',
    ],
    today: 'Oggi',
    now: 'Adesso',
    clear: 'Cancella',
    chooseDate: 'Scegli la data',
    chooseMonth: 'Scegli il mese',
    chooseYear: 'Scegli l’anno',
    prevMonth: 'Mese precedente',
    nextMonth: 'Mese successivo',
    prevYear: 'Anno precedente',
    nextYear: 'Anno successivo',
    weekHeader: 'Sett',
    accept: 'Sì',
    reject: 'No',
    choose: 'Scegli',
    cancel: 'Annulla',
    emptyMessage: 'Nessun risultato',
    emptyFilterMessage: 'Nessun risultato',
    dateFormat: 'dd/mm/yy',
  })
  addLocale('en', { firstDayOfWeek: 1, dateFormat: 'dd/mm/yy' })
  applyLang()
}
