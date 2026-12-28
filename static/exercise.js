// The parts of the exercise screen that every exercise shares. See templates/exercise.html.
function showMessage(text) {
    document.getElementById('exercise-message').textContent = text;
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
