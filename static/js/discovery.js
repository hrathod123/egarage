document.addEventListener("DOMContentLoaded", function () {

    initializeSearchLocation();

    initializeGarageMap();

});


/* =========================================
   BROWSER GEOLOCATION
========================================= */

function initializeSearchLocation() {

    const locationButton =
        document.getElementById("useSearchLocation");

    const clearButton =
        document.getElementById("clearSearchLocation");

    const locationMessage =
        document.getElementById("searchLocationMessage");

    const latitudeInput =
        document.getElementById("id_latitude");

    const longitudeInput =
        document.getElementById("id_longitude");

    const radiusInput =
        document.getElementById("id_radius");

    const sortInput =
        document.getElementById("id_sort");

    if (
        !locationButton ||
        !locationMessage ||
        !latitudeInput ||
        !longitudeInput
    ) {
        return;
    }

    let locationRequest = 0;


    locationButton.addEventListener("click", function () {

        if (!window.isSecureContext) {

            locationMessage.textContent =
                "Location detection requires HTTPS or localhost.";

            return;
        }

        if (!navigator.geolocation) {

            locationMessage.textContent =
                "Your browser does not support location detection.";

            return;
        }

        const requestId = ++locationRequest;

        locationButton.disabled = true;

        locationMessage.textContent =
            "Requesting your location...";


        navigator.geolocation.getCurrentPosition(

            function (position) {

                if (requestId !== locationRequest) {
                    return;
                }

                // Approximate coordinates:
                // avoid sending unnecessary GPS precision.

                latitudeInput.value =
                    position.coords.latitude.toFixed(3);

                longitudeInput.value =
                    position.coords.longitude.toFixed(3);

                if (sortInput) {

                    sortInput.value = "nearest";

                }

                locationMessage.textContent =
                    "Approximate location detected. " +
                    "Click Apply Search & Filters to continue.";

                locationButton.disabled = false;

            },


            function (error) {

                if (requestId !== locationRequest) {
                    return;
                }

                let message;

                switch (error.code) {

                    case 1:

                        message =
                            "Location permission was denied.";

                        break;

                    case 2:

                        message =
                            "Your current location is unavailable.";

                        break;

                    case 3:

                        message =
                            "The location request timed out.";

                        break;

                    default:

                        message =
                            "Unable to determine your location.";

                }

                locationMessage.textContent =
                    message +
                    " Search by city or enter coordinates manually.";

                locationButton.disabled = false;

            },

            {

                enableHighAccuracy: false,

                timeout: 15000,

                maximumAge: 60000

            }

        );

    });


    if (clearButton) {

        clearButton.addEventListener("click", function () {

            // Ignore any earlier location request
            // that finishes after clearing.

            locationRequest++;

            locationButton.disabled = false;

            latitudeInput.value = "";

            longitudeInput.value = "";

            if (radiusInput) {

                radiusInput.value = "";

            }

            if (
                sortInput &&
                sortInput.value === "nearest"
            ) {

                sortInput.value = "name";

            }

            locationMessage.textContent =
                "Location fields cleared. " +
                "Apply Search & Filters to update results.";

        });

    }

}


/* =========================================
   LEAFLET GARAGE MAP
========================================= */

function initializeGarageMap() {

    const loadButton =
        document.getElementById("loadGarageMap");

    const mapElement =
        document.getElementById("garageMap");

    const dataElement =
        document.getElementById("garage-map-data");

    const mapStatus =
        document.getElementById("garageMapStatus");

    if (
        !loadButton ||
        !mapElement ||
        !dataElement ||
        !mapStatus
    ) {
        return;
    }

    let map = null;


    loadButton.addEventListener("click", function () {

        if (map) {

            return;

        }

        if (typeof L === "undefined") {

            mapStatus.textContent =
                "The map library could not load. " +
                "Check your internet connection and refresh.";

            return;

        }

        let garages;

        try {

            garages = JSON.parse(
                dataElement.textContent
            );

        } catch (error) {

            mapStatus.textContent =
                "Unable to read garage location data.";

            return;

        }

        if (!Array.isArray(garages)) {

            return;

        }

        const validGarages = garages.filter(
            function (garage) {

                return (

                    Number.isFinite(garage.latitude) &&

                    Number.isFinite(garage.longitude) &&

                    garage.latitude >= -90 &&

                    garage.latitude <= 90 &&

                    garage.longitude >= -180 &&

                    garage.longitude <= 180

                );

            }
        );

        if (validGarages.length === 0) {

            mapStatus.textContent =
                "No valid garage locations are available.";

            return;

        }


        try {

            mapElement.hidden = false;

            map = L.map(
                mapElement,
                {
                    scrollWheelZoom: false
                }
            );

            const tiles = L.tileLayer(

                "https://tile.openstreetmap.org/{z}/{x}/{y}.png",

                {

                    maxZoom: 19,

                    referrerPolicy:
                        "strict-origin-when-cross-origin",

                    attribution:
                        '&copy; <a href="https://www.openstreetmap.org/copyright">' +
                        'OpenStreetMap</a> contributors'

                }

            );

            tiles.on("tileerror", function () {

                mapStatus.textContent =
                    "Some map tiles could not load. " +
                    "Service listings remain available.";

            });

            tiles.addTo(map);

            const bounds = [];


            validGarages.forEach(function (garage) {

                const coordinates = [
                    garage.latitude,
                    garage.longitude
                ];

                const marker = L.marker(
                    coordinates
                ).addTo(map);

                marker.bindPopup(
                    createGaragePopup(garage)
                );

                bounds.push(coordinates);

            });


            if (bounds.length === 1) {

                map.setView(
                    bounds[0],
                    15
                );

            } else {

                map.fitBounds(
                    bounds,
                    {
                        padding: [30, 30],
                        maxZoom: 15
                    }
                );

            }

            map.invalidateSize();

            mapStatus.textContent =
                validGarages.length +
                " garage location(s) displayed.";

            loadButton.hidden = true;

        } catch (error) {

            if (map) {

                map.remove();

                map = null;

            }

            mapElement.hidden = true;

            mapStatus.textContent =
                "Unable to initialize the map. " +
                "You can continue using the service list.";

        }

    });

}


/* =========================================
   SAFE GARAGE POPUP
========================================= */

function createGaragePopup(garage) {

    const popup = document.createElement("div");

    popup.className = "garage-popup";


    const name = document.createElement("strong");

    name.textContent = garage.name;

    popup.appendChild(name);


    const city = document.createElement("div");

    city.textContent = garage.city;

    popup.appendChild(city);


    if (Number.isInteger(garage.service_count)) {

        const count = document.createElement("div");

        count.textContent =
            garage.service_count +
            " matching service(s) on this page";

        popup.appendChild(count);

    }


    if (Number.isFinite(garage.distance)) {

        const distance = document.createElement("div");

        distance.textContent =
            garage.distance.toFixed(2) +
            " km away";

        popup.appendChild(distance);

    }


    if (
        typeof garage.url === "string" &&
        garage.url.startsWith("/") &&
        !garage.url.startsWith("//")
    ) {

        const link = document.createElement("a");

        link.href = garage.url;

        link.textContent = "View Garage Details";

        popup.appendChild(link);

    }

    return popup;

}