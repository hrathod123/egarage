document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('[data-star-options]').forEach(group => {
        const inputs = Array.from(group.querySelectorAll('input[type="radio"]'));
        const feedback = group.parentElement.querySelector('[data-star-feedback]');
        function render() {
            const selected = inputs.find(input => input.checked);
            const rating = selected ? Number(selected.value) : 0;
            inputs.forEach(input => input.closest('label').classList.toggle('filled', Number(input.value) <= rating));
            if (feedback) feedback.textContent = rating ? `${rating}/5 — ${['', 'Poor', 'Fair', 'Good', 'Very Good', 'Excellent'][rating]}` : 'Choose 1 to 5 stars.';
        }
        inputs.forEach(input => input.addEventListener('change', render));
        render();
    });
    document.querySelectorAll('form[data-review-delete]').forEach(form => {
        form.addEventListener('submit', event => {
            if (!window.confirm('Delete your review and its provider response?')) event.preventDefault();
        });
    });
});
