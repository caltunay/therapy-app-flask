// What the word, sentence and speech exercises share. See templates/word_exercise.html.
function sendText(text) {
    return sendForReply(ANSWER_URL, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: text })
    });
}

function showSolved(reply) {
    player.pause();
    document.getElementById('practice').hidden = false;
    const hints = document.getElementById('hints');
    if (hints) hints.hidden = true;
    showRight(reply.answer ? reply.message + ' ' + reply.answer : reply.message);
}

// One player, so two sounds never overlap
const player = new Audio();
let playingButton = null;

// isQuiet is for a sound nobody tapped for: no message if the phone blocks it
function play(url, button, { isQuiet = false } = {}) {
    if (playingButton) playingButton.classList.remove('is-playing');
    playingButton = button;
    button.classList.add('is-playing');
    // Set only when it changes, so a replay does not wait for the server again
    if (player.src !== url) player.src = url;
    player.currentTime = 0;
    player.play().catch(function (error) {
        // Stopped by a newer sound or by the next step
        if (error.name === 'AbortError') return;
        button.classList.remove('is-playing');
        if (!isQuiet) showMessage('Ses açılamadı. Bir daha dene.');
        player.removeAttribute('src');
    });
}

// The sound goes on, and another button now stands for it
function movePlayingMark(from, to) {
    if (playingButton !== from) return;
    to.classList.toggle('is-playing', from.classList.contains('is-playing'));
    from.classList.remove('is-playing');
    playingButton = to;
}

player.addEventListener('pause', function () {
    if (playingButton) playingButton.classList.remove('is-playing');
});

// On the whole page, because hints add their own buttons later
document.addEventListener('click', function (event) {
    const button = event.target.closest('[data-listen]');
    if (button) play(new URL(button.dataset.listen, location.href).href, button);
});

// Google takes at most one minute of speech
const MAX_RECORDING_MS = 55000;
const RECORDING_TYPES = ['audio/webm;codecs=opus', 'audio/ogg;codecs=opus'];

// The first tap starts recording and the second one ends it
function setUpRecording(button, { onStart, onDone }) {
    const label = button.querySelector('span');
    const startLabel = label.textContent;
    let recorder = null;
    let isStarting = false;

    button.addEventListener('click', async function () {
        if (recorder) {
            recorder.stop();
            return;
        }
        if (isStarting) return;
        isStarting = true;
        player.pause();
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1 } });
            const type = RECORDING_TYPES.find((name) => MediaRecorder.isTypeSupported(name));
            const pieces = [];
            recorder = new MediaRecorder(stream, type ? { mimeType: type } : {});
            const timer = setTimeout(() => recorder.stop(), MAX_RECORDING_MS);
            recorder.addEventListener('dataavailable', (event) => pieces.push(event.data));
            recorder.addEventListener('stop', function () {
                const sound = new Blob(pieces, { type: recorder.mimeType });
                clearTimeout(timer);
                stream.getTracks().forEach((track) => track.stop());
                recorder = null;
                button.classList.remove('is-recording');
                label.textContent = startLabel;
                onDone(sound);
            });
            recorder.start();
            button.classList.add('is-recording');
            label.textContent = 'Bitti';
            onStart();
        } catch (error) {
            recorder = null;
            showMessage('Mikrofon açılamadı. Mikrofon iznini kontrol et.');
        } finally {
            isStarting = false;
        }
    });
}

// Sen söyle: the patient hears their own voice. It stays on the device.
const sayButton = document.getElementById('say-button');
setUpRecording(sayButton, {
    onStart: function () {},
    onDone: function (sound) { play(URL.createObjectURL(sound), sayButton); }
});
