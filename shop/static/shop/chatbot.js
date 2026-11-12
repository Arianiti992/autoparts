(function () {
    var fab = document.getElementById('chat-fab'), box = document.getElementById('chat-box');
    if (!fab || !box) return;
    var log = document.getElementById('chat-log'), form = document.getElementById('chat-form'),
        input = document.getElementById('chat-input'), history = [];
    var T = box.dataset;
    var csrf = (document.querySelector('[name=csrfmiddlewaretoken]') || {}).value;

    function add(text, who) {
        var d = document.createElement('div');
        d.className = 'chat-msg ' + who; d.textContent = text;
        log.appendChild(d); log.scrollTop = log.scrollHeight; return d;
    }
    function addProducts(list) {
        list.forEach(function (p) {
            var a = document.createElement('a');
            a.className = 'chat-prod'; a.href = p.url;
            var thumb;
            if (p.image) { thumb = document.createElement('img'); thumb.src = p.image; thumb.alt = ''; }
            else { thumb = document.createElement('div'); thumb.className = 'ph'; }
            var info = document.createElement('div');
            var b = document.createElement('strong'); b.textContent = p.name;
            var s = document.createElement('div');
            s.textContent = p.price + ' € · ' + (p.in_stock ? T.inStock : T.outStock);
            info.appendChild(b); info.appendChild(s);
            a.appendChild(thumb); a.appendChild(info); log.appendChild(a);
        });
        log.scrollTop = log.scrollHeight;
    }
    function toggle(open) {
        box.classList.toggle('open', open);
        if (open) {
            if (!log.children.length) add(T.greeting, 'bot');
            input.focus();
        }
    }
    fab.addEventListener('click', function () { toggle(!box.classList.contains('open')); });
    document.getElementById('chat-close').addEventListener('click', function () { toggle(false); });

    form.addEventListener('submit', function (e) {
        e.preventDefault();
        var text = input.value.trim(); if (!text) return;
        input.value = ''; add(text, 'user');
        var wait = add(T.wait, 'bot');
        fetch(box.dataset.url, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf },
            body: JSON.stringify({ message: text, history: history.slice(-6) })
        }).then(function (r) { return r.json().then(function (d) { return { ok: r.ok, d: d }; }); })
          .then(function (res) {
              wait.remove();
              if (!res.ok) { add(res.d.error || T.errorGeneric, 'bot'); return; }
              add(res.d.reply, 'bot'); addProducts(res.d.products);
              history.push({ role: 'user', content: text }, { role: 'assistant', content: res.d.reply });
          })
          .catch(function () { wait.remove(); add(T.errorNet, 'bot'); });
    });
})();
