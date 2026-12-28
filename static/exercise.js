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

const optionsButton = document.getElementById('options-button');
if (optionsButton) {
    optionsButton.addEventListener('click', function () {
        const options = document.getElementById('options');
        options.hidden = !options.hidden;
        optionsButton.setAttribute('aria-expanded', String(!options.hidden));
    });
}
