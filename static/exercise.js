// The parts of the exercise screen that every exercise shares. See templates/exercise.html.
function showMessage(text) {
    document.getElementById('exercise-message').textContent = text;
}

function showNoConnection() {
    showMessage('Bağlantı kurulamadı. Bir daha dene.');
}

function sendForReply(url, options) {
    return sendInOrder(url, options).then(function (response) {
        if (!response.ok) throw new Error(response.status);
        return response.json();
    });
}

function showRight(text) {
    showEnd(text, true);
}

// Swaps in the buttons for a finished item. The bottom area turns green for a right answer.
function showEnd(text, isRight) {
    showMessage(text);
    document.getElementById('exercise-bottom').classList.toggle('is-right', isRight);
    document.getElementById('buttons').hidden = true;
    document.getElementById('buttons-after').hidden = false;
    buttonsChangedAt = performance.now();
    const bar = document.querySelector('.exercise-progress .is-current');
    if (bar) bar.classList.replace('is-current', 'is-done');
}

// A slow double tap must not also press the button that takes the first one's place,
// on this page or the next. So the bottom buttons rest after each tap, also one on the page before,
// and for a moment after new buttons appear, before anyone can have read them.
const REST_AFTER_TAP_MS = 700;
const REST_AFTER_CHANGE_MS = 400;
const LAST_TAP = 'last_bottom_tap';
let buttonsChangedAt = performance.now();
document.getElementById('exercise-bottom').addEventListener('click', function (event) {
    const sinceTap = Date.now() - Number(sessionStorage.getItem(LAST_TAP));
    // Below 0 the clock of the device was changed
    const isSecondTap = sinceTap >= 0 && sinceTap < REST_AFTER_TAP_MS;
    if (isSecondTap || performance.now() - buttonsChangedAt < REST_AFTER_CHANGE_MS) {
        event.preventDefault();
        event.stopPropagation();
        return;
    }
    sessionStorage.setItem(LAST_TAP, Date.now());
}, true);

const optionsButton = document.getElementById('options-button');
if (optionsButton) {
    optionsButton.addEventListener('click', function () {
        const options = document.getElementById('options');
        options.hidden = !options.hidden;
        optionsButton.setAttribute('aria-expanded', String(!options.hidden));
    });
}

// Going back can show an old item as it was. It no longer matches the login session.
window.addEventListener('pageshow', function (event) {
    if (event.persisted) location.reload();
});

// An open keyboard covers the page on iPhones without making it smaller. This fits the screen
// into the part that is still visible, so the answer box and buttons sit right above the keyboard.
const SHORT_SCREEN = 600;
const visible = window.visualViewport;
function fitVisiblePart() {
    // Zooming in also makes the visible part smaller, and must not move anything
    if (visible.scale > 1.01) return;
    document.body.style.height = visible.height + 'px';
    document.body.classList.toggle('is-short', visible.height < SHORT_SCREEN);
    window.scrollTo(0, 0);
}
if (visible) {
    visible.addEventListener('resize', fitVisiblePart);
    visible.addEventListener('scroll', fitVisiblePart);
    fitVisiblePart();
}
