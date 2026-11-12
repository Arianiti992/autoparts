/* Butoni diell/hënë: ndërron temën light/dark dhe e kujton zgjedhjen në shfletues. */
(function () {
    var root = document.documentElement;
    function current() {
        var t = root.getAttribute('data-theme');
        if (t === 'light' || t === 'dark') return t;
        return matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light';
    }
    document.querySelectorAll('#theme-toggle').forEach(function (btn) {
        btn.addEventListener('click', function () {
            var next = current() === 'dark' ? 'light' : 'dark';
            root.setAttribute('data-theme', next);
            try { localStorage.setItem('theme', next); } catch (e) {}
        });
    });
})();
