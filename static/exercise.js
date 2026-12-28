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

// Turns the bottom area green and swaps in the buttons for a right answer
function showRight(text) {
    showMessage(text);
    document.getElementById('exercise-bottom').classList.add('is-right');
    document.getElementById('buttons').hidden = true;
    document.getElementById('buttons-after').hidden = false;
    const bar = document.querySelector('.exercise-progress .is-current');
    if (bar) bar.classList.replace('is-current', 'is-done');
}

// A slow double tap must not also press the button that takes the first one's place,
// on this page or the next. So the bottom buttons rest for a moment after each tap and page load.
const REST_MS = 700;
let restUntil = performance.now() + REST_MS;
document.getElementById('exercise-bottom').addEventListener('click', function (event) {
    if (performance.now() < restUntil) {
        event.preventDefault();
        event.stopPropagation();
        return;
    }
    restUntil = performance.now() + REST_MS;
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
