document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('[data-sd-count]').forEach(counter => {
        const field = document.getElementById(counter.dataset.sdCount);
        if (!field) return;
        const update = () => { counter.textContent = `${field.value.length} / ${counter.dataset.max}`; };
        field.addEventListener('input', update);
        update();
    });
    const chat = document.getElementById('sdChat');
    if (chat && !new URLSearchParams(window.location.search).has('chat_page')) {
        chat.scrollTop = chat.scrollHeight;
    }
});
