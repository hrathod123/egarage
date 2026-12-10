document.addEventListener("DOMContentLoaded", function () {

    const locationButton =
        document.getElementById("detectLocation");

    const locationMessage =
        document.getElementById("locationMessage");

    const latitudeInput =
        document.getElementById("id_latitude");

    const longitudeInput =
        document.getElementById("id_longitude");

    if (
        !locationButton ||
        !locationMessage ||
        !latitudeInput ||
        !longitudeInput
    ) {
        return;
    }

    locationButton.addEventListener("click", function () {

        if (!navigator.geolocation) {

            locationMessage.textContent =
                "Your browser does not support geolocation.";

            return;
        }

        locationButton.disabled = true;

        locationMessage.textContent =
            "Detecting your current location...";

        navigator.geolocation.getCurrentPosition(

            function (position) {

                latitudeInput.value =
                    position.coords.latitude.toFixed(6);

                longitudeInput.value =
                    position.coords.longitude.toFixed(6);

                locationMessage.textContent =
                    "Location detected. Verify these coordinates " +
                    "before saving. Estimated accuracy: " +
                    Math.round(position.coords.accuracy) +
                    " metres.";

                locationButton.disabled = false;

            },

            function (error) {

                let message;

                switch (error.code) {

                    case 1:
                        message =
                            "Location permission was denied.";
                        break;

                    case 2:
                        message =
                            "Current location is unavailable.";
                        break;

                    case 3:
                        message =
                            "Location request timed out.";
                        break;

                    default:
                        message =
                            "Unable to detect location.";

                }

                locationMessage.textContent =
                    message +
                    " You can enter coordinates manually.";

                locationButton.disabled = false;

            },

            {
                enableHighAccuracy: true,
                timeout: 15000,
                maximumAge: 0
            }

        );

    });

});