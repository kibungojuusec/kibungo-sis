(function() {
    const enFixes = [
        [/\bstudent is able\b/gi, 'students are able'],
        [/\bstudents was\b/gi, 'students were'],
        [/\bstudent were\b/gi, 'student was'],
        [/\btecher\b/gi, 'teacher'],
        [/\bstudetns\b/gi, 'students'],
        [/\bstudnets\b/gi, 'students'],
        [/\bexplan\b/gi, 'explain'],
        [/\bidentfy\b/gi, 'identify'],
        [/\bdiffrent\b/gi, 'different'],
        [/\bpictuers\b/gi, 'pictures'],
        [/\bdevelopement\b/gi, 'development'],
        [/\bbussines\b/gi, 'business'],
        [/\bi\b/g, 'I'],
        [/\bdont\b/gi, "don't"],
        [/\bdidnt\b/gi, "didn't"],
        [/\bcant\b/gi, "can't"]
    ];
    function polishBox(el) {
        if (!el || !el.value || el.readOnly || el.disabled) return;
        const skipTypes = ['password', 'email', 'url', 'date', 'number', 'hidden'];
        if (el.tagName === 'INPUT' && skipTypes.includes((el.type || '').toLowerCase())) return;
        let s = el.value.replace(/\s{2,}/g, ' ').trim();
        for (const [rx, rep] of enFixes) { s = s.replace(rx, rep); }
        s = s.replace(/(^\s*[a-z])|([.!?]\s+[a-z])/g, m => m.toUpperCase());
        el.value = s;
    }
    document.addEventListener('DOMContentLoaded', () => {
        document.querySelectorAll('textarea, input[type="text"]').forEach(el => {
            el.setAttribute('spellcheck', 'true');
            el.setAttribute('lang', 'en');
            el.addEventListener('blur', () => polishBox(el));
        });
    });
    document.addEventListener('submit', e => {
        e.target.querySelectorAll('textarea, input[type="text"]').forEach(polishBox);
    });
})();
