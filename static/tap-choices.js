// Exercises where the patient taps one of a few choices. See tap_choices.py.
// Every choice is a button with data-place inside #choices. Other buttons in there never count.
// onTap runs on each tap, before the reply. onOver runs once, when the right choice is known.
// onWrong runs after the reply to each wrong tap. After the last one, it runs after onOver.
function setUpChoices({ onTap = function () {}, onWrong = function () {}, onOver = function () {} }) {
    const choices = document.getElementById('choices');
    let isOver = false;

    function finish(reply) {
        isOver = true;
        for (const other of choices.querySelectorAll('[data-place]')) {
            const isRight = Number(other.dataset.place) === reply.right_place;
            other.disabled = true;
            other.classList.toggle('is-found', isRight);
            other.classList.toggle('is-wrong', !isRight);
        }
        document.getElementById('practice').hidden = false;
        showEnd(reply.message, reply.is_right);
        onOver(reply);
    }

    // The patient came back to this item
    for (const place of SO_FAR.wrong_places) {
        const choice = choices.querySelector(`[data-place="${place}"]`);
        choice.disabled = true;
        choice.classList.add('is-wrong');
    }
    if (SO_FAR.reply) finish(SO_FAR.reply);

    choices.addEventListener('click', function (event) {
        const choice = event.target.closest('[data-place]');
        if (!choice || isOver) return;
        // Each choice counts once, so a double tap is not a second try
        choice.disabled = true;
        choice.classList.add('is-waiting');
        onTap(choice);
        sendText(choice.dataset.place)
            .then(function (reply) {
                // A tap sent just before the last one was confirmed
                if (isOver) return;
                if (!reply.is_over) {
                    choice.classList.add('is-wrong');
                    showMessage(reply.message);
                    onWrong();
                    return;
                }
                finish(reply);
                if (!reply.is_right) onWrong();
            })
            .catch(function () {
                choice.disabled = false;
                showNoConnection();
            })
            .finally(function () { choice.classList.remove('is-waiting'); });
    });
}
