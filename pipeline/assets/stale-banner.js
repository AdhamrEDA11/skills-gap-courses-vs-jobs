/* Skills Gap: stale-copy banner. Dependency-free, one file, no build step.
   Drop into every page the site builder writes, as the last element inside <body>:

     <script>__STALE_BANNER__</script>

   What it does: reads the collection date the page itself printed ("Data collected YYYY-MM-DD"),
   fetches the published manifest from main with a cache-buster, and compares the manifest's
   run_date with the printed date. If they differ, or if the page printed no date at all, it puts a
   plain banner at the top of the page saying it is an old copy, with a reload button.
   If the manifest cannot be fetched, it shows nothing: a failed check must never raise a false alarm. */
(function () {
  var MANIFEST = 'https://raw.githubusercontent.com/AdhamrEDA11/skills-gap-courses-vs-jobs/main/data/published/manifest.json';
  var RX = /Data collected (\d{4}-\d{2}-\d{2})/;

  function banner(text) {
    if (document.getElementById('stale-copy-banner')) return;
    var bar = document.createElement('div');
    bar.id = 'stale-copy-banner';
    bar.setAttribute('role', 'alert');
    bar.style.cssText = 'position:sticky;top:0;z-index:2147483647;background:#fdecea;border-bottom:3px solid #c0392b;' +
      'color:#7b1e12;font:14px/1.45 "Segoe UI",Arial,sans-serif;padding:10px 16px;display:flex;gap:12px;align-items:center;flex-wrap:wrap';
    var msg = document.createElement('span');
    msg.textContent = text;
    var btn = document.createElement('button');
    btn.type = 'button';
    btn.textContent = 'Reload';
    btn.style.cssText = 'font:inherit;padding:4px 12px;border:1px solid #c0392b;background:#fff;color:#c0392b;border-radius:4px;cursor:pointer';
    btn.onclick = function () { location.reload(); };
    bar.appendChild(msg);
    bar.appendChild(btn);
    document.body.insertBefore(bar, document.body.firstChild);
  }

  function check() {
    var m = (document.body.textContent || '').match(RX);
    var printed = m ? m[1] : null;
    fetch(MANIFEST + '?cb=' + Date.now(), { cache: 'no-store' })
      .then(function (r) { if (!r.ok) throw new Error('manifest ' + r.status); return r.json(); })
      .then(function (man) {
        if (!man || !man.run_date) return;                  // nothing to compare against: say nothing
        if (!printed) {
          banner('This page is an old copy. It carries no collection date, so it cannot be checked against the current data (' + man.run_date + ').');
        } else if (printed !== man.run_date) {
          banner('This page is an old copy: it was built from the ' + printed + ' data, and the current data is ' + man.run_date + '.');
        }
      })
      .catch(function () { /* network or parse failure: show nothing rather than a false warning */ });
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', check);
  else check();
})();
