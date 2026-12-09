document.addEventListener("DOMContentLoaded", function () {

    // =====================================
    // Mobile navigation menu
    // =====================================

    const menuToggle = document.getElementById("menuToggle");

    const navLinks = document.getElementById("navLinks");

    if (menuToggle && navLinks) {

        menuToggle.addEventListener("click", function () {

            const isOpen = navLinks.classList.toggle("open");

            menuToggle.setAttribute(
                "aria-expanded",
                String(isOpen)
            );

        });

    }


    // =====================================
    // Password show / hide
    // =====================================

    const passwordButtons = document.querySelectorAll(
        "[data-password]"
    );

    passwordButtons.forEach(function (button) {

        button.addEventListener("click", function () {

            const inputId = button.dataset.password;

            const passwordInput =
                document.getElementById(inputId);

            if (!passwordInput) {
                return;
            }

            const isHidden =
                passwordInput.type === "password";

            passwordInput.type =
                isHidden ? "text" : "password";

            button.textContent =
                isHidden ? "Hide" : "Show";

            button.setAttribute(
                "aria-pressed",
                String(isHidden)
            );

        });

    });

});