document.addEventListener("DOMContentLoaded", function () {

    initializeAppointmentDate();

    initializeCancellationConfirmation();

    initializeReferenceCopy();

});


function initializeAppointmentDate() {

    const form = document.getElementById(
        "appointmentDateForm"
    );

    const dateInput = form
        ? form.querySelector('input[type="date"]')
        : null;

    if (!form || !dateInput) {
        return;
    }

    dateInput.addEventListener("change", function () {

        if (dateInput.value && dateInput.checkValidity()) {

            form.requestSubmit();

        }

    });

}


function initializeCancellationConfirmation() {

    document.querySelectorAll(
        "form[data-confirm]"
    ).forEach(function (form) {

        form.addEventListener("submit", function (event) {

            const message = form.dataset.confirm;

            if (!window.confirm(message)) {

                event.preventDefault();

            }

        });

    });

}


function initializeReferenceCopy() {

    const buttons = document.querySelectorAll(
        "[data-copy-reference]"
    );

    const feedback = document.getElementById(
        "copyReferenceMessage"
    );

    buttons.forEach(function (button) {

        button.addEventListener("click", async function () {

            const reference = button.dataset.copyReference;

            try {

                await navigator.clipboard.writeText(reference);

                if (feedback) {
                    feedback.textContent =
                        "Booking reference copied successfully.";
                }

            } catch (error) {

                if (feedback) {
                    feedback.textContent =
                        "Please select and copy the reference manually.";
                }

            }

        });

    });

}