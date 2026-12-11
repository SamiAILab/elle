/* Sámi AI Lab shared UI
 *
 * Shared responsibilities:
 * - UI language loading
 * - Shared header/footer translations
 * - Popup handling
 * - FAQ rendering
 * - Privacy notice rendering
 */

const $ = id => document.getElementById(id);
const $$ = selector => document.querySelectorAll(selector);

const SUPPORTED_UI_LANGS = ['sme', 'no', 'fi', 'ru', 'en'];
const DEFAULT_UI_LANG = document.documentElement.dataset.defaultUiLanguage || 'no';
const UI_STRINGS = {};
let uiLang = localStorage.getItem('uiLang') || DEFAULT_UI_LANG;

// Create a DOM element with optional class and text
function createElement(tag, className = '', text) {
    const element = document.createElement(tag);
    if (className) element.className = className;
    if (text !== undefined) element.textContent = text;
    return element;
}

// Load one language JSON file
async function loadLanguage(lang) {
    if (UI_STRINGS[lang]) return;

    try {
        const response = await fetch(`/static/i18n/${lang}.json`);
        if (!response.ok) throw new Error(`Language file missing: ${lang}`);
        UI_STRINGS[lang] = await response.json();
    } catch {
        console.warn(`Missing language file: ${lang}`);
        UI_STRINGS[lang] = {};
    }
}

// Translation helper
function t(key) {
    const selected = UI_STRINGS[uiLang]?.[key];
    const norwegian = UI_STRINGS.no?.[key];
    const english = UI_STRINGS.en?.[key];

    if (selected === undefined && norwegian === undefined && english === undefined) {
        console.warn(`Missing translation: ${key} (${uiLang})`);
    }

    return selected ?? norwegian ?? english ?? key;
}

window.SamiAILabUI = window.SamiAILabUI || {};
window.SamiAILabUI.t = t;

// Translate shared elements with data-i18n
function translateSharedElements() {
    $$('[data-i18n]').forEach(element => {
        element.textContent = t(element.dataset.i18n);
    });
}

// Translate shared element attributes
function translateSharedAttributes() {
    $$('[data-i18n-title]').forEach(element => {
        const key = element.dataset.i18nTitle;
        const value = t(key);
        if (value && value !== key) element.title = value;
    });

    const languages = t('languages');

    $$('[data-i18n-language]').forEach(element => {
        const code = element.dataset.i18nLanguage;
        element.textContent = languages && typeof languages === 'object' ? languages[code] || code : code;
    });
}

// Apply UI language
async function applyLanguage(lang) {
    if (!SUPPORTED_UI_LANGS.includes(lang)) lang = DEFAULT_UI_LANG;

    await loadLanguage('no');
    await loadLanguage('en');
    if (lang !== 'no' && lang !== 'en') await loadLanguage(lang);

    uiLang = lang;
    localStorage.setItem('uiLang', lang);
    document.documentElement.lang = lang;

    const title = t('title');
    if (title && title !== 'title') document.title = title;

    translateSharedElements();
    translateSharedAttributes();

    const selector = $('uiLanguage');
    if (selector) selector.value = lang;

    window.dispatchEvent(new CustomEvent('samiailab:languagechange', {
        detail: { language: lang }
    }));
}

// Language selector
function initLanguageSelector() {
    const selector = $('uiLanguage');
    if (!selector) return;

    selector.value = uiLang;
    selector.addEventListener('change', event => applyLanguage(event.target.value));
}

// Open popup
function openPopup(type) {
    const popup = $('mainPopup');
    const content = $('popupContent');
    const template = document.querySelector(`[data-template="${type}"]`);
    if (!popup || !content || !template) return;

    content.innerHTML = template.innerHTML;
    popup.classList.remove('hidden');
    popup.classList.add('flex');
    document.body.style.overflow = 'hidden';

    if (type === 'faq') renderFAQ();
    if (type === 'privacy') renderPrivacy();
}

// Close popup
function closePopup() {
    const popup = $('mainPopup');
    if (!popup) return;

    popup.classList.add('hidden');
    popup.classList.remove('flex');
    document.body.style.overflow = '';
}

// Popup events
function initPopups() {
    $$('[data-open]').forEach(element =>
        element.addEventListener('click', () => openPopup(element.dataset.open))
    );

    $$('[data-close]').forEach(element =>
        element.addEventListener('click', closePopup)
    );

    document.addEventListener('click', event => {
        if (event.target === $('mainPopup')) closePopup();
    });

    document.addEventListener('keydown', event => {
        if (event.key === 'Escape') closePopup();
    });
}

// Render FAQ from locale JSON
function renderFAQ() {
    const container = $('faqPopupContent');
    const faq = t('faq');
    if (!container || !Array.isArray(faq)) return;

    container.replaceChildren();

    faq.forEach(item => {
        if (item.t) {
            container.append(createElement('h2', 'text-xl font-bold mb-4', item.t));
            return;
        }

        const block = createElement('div', 'space-y-3 text-sm leading-relaxed mb-4');
        block.append(
            createElement('h3', 'text-lg font-semibold', item.q),
            createElement('p', '', item.a)
        );
        container.append(block);
    });
}

// Render Privacy from locale JSON
function renderPrivacy() {
    const container = $('privacyPopupContent');
    const privacy = t('privacy');
    if (!container || !privacy || typeof privacy !== 'object') return;

    container.replaceChildren();
    container.append(createElement('h2', 'text-xl font-bold mb-4', privacy.title));

    const firstGroup = createElement('div', 'space-y-3 text-sm leading-relaxed');
    privacy.sections?.forEach(section => appendPrivacySection(firstGroup, section));
    container.append(firstGroup);

    if (privacy.detailTitle) {
        container.append(createElement('h2', 'text-xl font-bold my-4', privacy.detailTitle));
    }

    const detailGroup = createElement('div', 'space-y-3 text-sm leading-relaxed');
    privacy.details?.forEach(section => appendPrivacySection(detailGroup, section));
    container.append(detailGroup);
}

// Render one privacy section
function appendPrivacySection(container, section) {
    if (section.title) {
        container.append(createElement('h3', 'text-lg font-semibold', section.title));
    }

    section.paragraphs?.forEach(text =>
        container.append(createElement('p', '', text))
    );
}

// Optional public API
window.SamiAILabUI = {
    t,
    applyLanguage,
    openPopup,
    closePopup,
    getLanguage: () => uiLang
};

// Initialize
async function init() {
    initLanguageSelector();
    initPopups();
    await applyLanguage(uiLang);
}

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
else init();