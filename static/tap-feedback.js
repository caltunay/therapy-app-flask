// Shows at once that a tap arrived, while the server is still busy. The styles are in css/base.css.
// iPhones only use :active on a page that listens for touches.
document.addEventListener('touchstart', function () {}, { passive: true });

document.addEventListener('click', function (event) {
    const link = event.target.closest('a[href]');
    // defaultPrevented: a bottom button that ignored a double tap
    if (!link || event.defaultPrevented || link.target || link.protocol === 'mailto:'
        || event.ctrlKey || event.metaKey || event.shiftKey) return;
    link.classList.add('is-waiting');
});

// Going back can show the page as it was left
window.addEventListener('pageshow', function (event) {
    if (!event.persisted) return;
    for (const link of document.querySelectorAll('a.is-waiting')) link.classList.remove('is-waiting');
});
