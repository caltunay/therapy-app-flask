// The hint button in the typing exercises. It always offers the next hint, which is read aloud.
// Used hints shrink to a small grey line. See word_hints.py for the steps.
const hintButton = document.getElementById('hint-button');
const hints = document.getElementById('hints');

function keepHintInView() {
    // The newest hint is the last thing in the middle part
    const middle = document.querySelector('.exercise-main');
    if (hints.lastElementChild) middle.scrollTop = middle.scrollHeight;
}

function hintUrl(url, number) {
    const full = new URL(url, location.href);
    full.searchParams.set('number', number);
    return full.href;
}

// Resolves at once for people who turned off motion
function whenStill(element) {
    return Promise.allSettled(element.getAnimations().map((animation) => animation.finished));
}

function offerHint(hint) {
    hintButton.classList.remove('is-gone');
    hintButton.hidden = !hint;
    if (!hint) return;
    hintButton.dataset.number = hint.number;
    hintButton.dataset.kind = hint.kind;
    hintButton.querySelector('i').textContent = hint.number;
    hintButton.querySelector('span').textContent = 'İpucu: ' + hint.name;
    hintButton.classList.add('is-next');
}

function showHint(hint) {
    const last = hints.lastElementChild;
    if (last) last.classList.add('is-old');
    const card = document.getElementById('hint-card').content.firstElementChild.cloneNode(true);
    card.dataset.kind = hint.kind;
    card.querySelector('b').textContent = hint.name;
    card.querySelector('span').textContent = hint.text;
    card.querySelector('button').dataset.listen = hintUrl(hintButton.dataset.listenHint, hint.number);
    hints.append(card);
    return card;
}

let isHinting = false;
hintButton.addEventListener('click', function () {
    // The try on its way may be right, and then there is nothing left to hint at
    if (isChecking || isHinting) return;
    isHinting = true;
    showMessage('');
    const number = hintButton.dataset.number;
    // Started by the tap itself, because iPhones block sounds that start later
    play(hintUrl(hintButton.dataset.listenHint, number), hintButton);
    hintButton.classList.remove('is-next');
    hintButton.classList.add('is-gone');
    Promise.all([
        sendForReply(hintUrl(hintButton.dataset.showHint, number), { method: 'POST' }),
        whenStill(hintButton)
    ])
        .then(function ([hint]) {
            // The right answer was sent while the hint was on its way
            if (typing.closest('[hidden]')) return;
            showHint(hint);
            offerHint(hint.next);
            keepHintInView();
        })
        .catch(function () {
            hintButton.classList.remove('is-gone');
            showNoConnection();
        })
        .finally(function () { isHinting = false; });
});
