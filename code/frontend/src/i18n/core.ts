import { useSyncExternalStore } from 'react'
import { locale as setPrimeLocale } from 'primereact/api'

/**
 * Lingua dell'interfaccia: inglese (predefinita) o italiano.
 *
 * I testi stanno vicino a chi li usa, in oggetti { en, it } con la stessa forma
 * (defineMessages): TypeScript segnala ogni testo che manca in una delle due lingue.
 * Nei componenti si leggono con useMessages(); nel codice fuori da React (etichette,
 * formati, schemi zod) con msg(), che legge la lingua corrente al momento della chiamata.
 */
export type Lang = 'en' | 'it'

export const LANGS: readonly Lang[] = ['en', 'it']

const STORAGE_KEY = 'flowsync.lang'

function initialLang(): Lang {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    if (saved === 'en' || saved === 'it') return saved
  } catch {
    // localStorage non disponibile (navigazione privata restrittiva): resta l'inglese
  }
  return 'en'
}

let current: Lang = initialLang()
const listeners = new Set<() => void>()

export const getLang = (): Lang => current

/** Cambia lingua: la ricorda, aggiorna <html lang> e i testi di PrimeReact, ridisegna l'app. */
export function setLang(lang: Lang) {
  if (lang === current) return
  current = lang
  try {
    localStorage.setItem(STORAGE_KEY, lang)
  } catch {
    // vedi initialLang
  }
  applyLang()
  listeners.forEach((listener) => listener())
}

/** Allinea documento e PrimeReact alla lingua corrente (all'avvio e a ogni cambio). */
export function applyLang() {
  document.documentElement.lang = current
  setPrimeLocale(current)
}

function subscribe(listener: () => void) {
  listeners.add(listener)
  return () => listeners.delete(listener)
}

/** Lingua corrente; il componente si ridisegna quando cambia. */
export const useLang = (): Lang => useSyncExternalStore(subscribe, getLang)

/** Locale per Intl e per i campi numerici di PrimeReact: date e numeri nel formato della lingua. */
export const intlLocale = (lang: Lang = current) => (lang === 'en' ? 'en-GB' : 'it-IT')

export type Messages<T> = { en: T; it: T }

/** Allarga i letterali ("Save" -> string) così l'italiano può avere testi diversi. */
type Widen<T> = T extends string
  ? string
  : T extends (...args: infer A) => infer R
    ? (...args: A) => Widen<R>
    : T extends object
      ? { [K in keyof T]: Widen<T[K]> }
      : T

/** Testi in due lingue: la forma viene dall'inglese, l'italiano deve avere le stesse chiavi. */
export const defineMessages = <T>(en: T, it: NoInfer<Widen<T>>): Messages<Widen<T>> => ({
  en: en as Widen<T>,
  it,
})

/** Testi nella lingua corrente, per i componenti (si ridisegnano al cambio di lingua). */
export function useMessages<T>(messages: Messages<T>): T {
  return messages[useLang()]
}

/** Testi nella lingua corrente, fuori da React. Leggerli al momento dell'uso, non all'import. */
export const msg = <T>(messages: Messages<T>): T => messages[current]

/**
 * Tabella con chiavi fisse (stati, ruoli, codici d'errore) che restituisce sempre il testo
 * della lingua corrente: TABLE[key] si usa come un oggetto normale.
 */
export function localized<K extends string, V>(tables: {
  en: Record<K, V>
  it: Record<K, V>
}): Record<K, V> {
  const result = {} as Record<K, V>
  for (const key of Object.keys(tables.en) as K[]) {
    Object.defineProperty(result, key, { enumerable: true, get: () => tables[current][key] })
  }
  return result
}

/** Formattatore Intl ricreato solo quando cambia la lingua. */
export function perLang<F>(make: (locale: string) => F): () => F {
  const cache = new Map<Lang, F>()
  return () => {
    let f = cache.get(current)
    if (!f) {
      f = make(intlLocale())
      cache.set(current, f)
    }
    return f
  }
}

/**
 * Messaggi di validazione per zod nella lingua corrente, letti quando il campo viene
 * controllato: const t = zodMessages(messages); z.string().min(1, t('required')).
 */
export function zodMessages<T>(messages: Messages<T>) {
  type TextKey = { [K in keyof T]: T[K] extends string ? K : never }[keyof T]
  return (key: TextKey) => ({ error: () => msg(messages)[key] as string })
}
