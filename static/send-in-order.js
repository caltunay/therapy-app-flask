// Sends requests one after another. Each reply replaces the login session cookie, so two
// at once would overwrite each other: a late reply could even bring the previous item back.
let lastRequest = Promise.resolve();

function sendInOrder(url, options) {
    const request = lastRequest.then(() => fetch(url, options));
    lastRequest = request.catch(() => {});
    return request;
}
