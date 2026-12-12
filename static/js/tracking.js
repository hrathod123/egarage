document.addEventListener("DOMContentLoaded", function () {

    const app = document.getElementById("trackingApp");

    if (!app) {
        return;
    }

    const bookingId = app.dataset.bookingId;
    const stateUrl = app.dataset.stateUrl;

    const connectionStatus =
        document.getElementById("connectionStatus");

    let socket = null;
    let reconnectTimer = null;
    let pollingTimer = null;
    let stopped = false;
    let requestNumber = 0;
    let lastMessageKey = null;


    /* =====================================
       SMALL DOM HELPERS
    ===================================== */

    function setText(id, value) {

        const element = document.getElementById(id);

        if (element) {
            element.textContent = value;
        }

    }


    function setVisible(id, visible) {

        const element = document.getElementById(id);

        if (element) {
            element.hidden = !visible;
        }

    }


    function setConnection(label, online) {

        connectionStatus.textContent = label;

        connectionStatus.classList.toggle(
            "online",
            online
        );

    }


    /* =====================================
       WEBSOCKET CONNECTION
    ===================================== */

    function connectSocket() {

        if (stopped) {
            return;
        }

        if (!window.WebSocket) {

            setConnection("Automatic refresh mode", false);

            return;

        }

        const protocol =
            window.location.protocol === "https:"
                ? "wss:"
                : "ws:";

        const socketUrl =
            `${protocol}//${window.location.host}` +
            `/ws/bookings/${bookingId}/`;

        socket = new WebSocket(socketUrl);


        socket.addEventListener("open", function () {

            setConnection("Live connection active", true);

            refreshTracking();

        });


        socket.addEventListener("message", function (event) {

            try {

                const data = JSON.parse(event.data);

                if (data.type === "booking_update") {

                    refreshTracking();

                }

            } catch (error) {

                console.error("Invalid tracking event.");

            }

        });


        socket.addEventListener("error", function () {

            setConnection("Live connection unavailable", false);

        });


        socket.addEventListener("close", function (event) {

            if (stopped) {
                return;
            }

            setConnection("Automatic refresh mode", false);

            if (event.code === 4403) {

                refreshTracking();

                return;

            }

            clearTimeout(reconnectTimer);

            reconnectTimer = setTimeout(
                connectSocket,
                5000
            );

        });

    }


    /* =====================================
       LOAD AUTHORIZED TRACKING DATA
    ===================================== */

    async function refreshTracking() {

        if (stopped) {
            return;
        }

        const currentRequest = ++requestNumber;

        try {

            const response = await fetch(stateUrl, {

                method: "GET",

                credentials: "same-origin",

                cache: "no-store",

                headers: {
                    "Accept": "application/json"
                }

            });

            if (currentRequest !== requestNumber) {
                return;
            }

            if (
                response.redirected ||
                response.status === 401 ||
                response.status === 403 ||
                response.status === 404
            ) {

                stopped = true;

                clearInterval(pollingTimer);
                clearTimeout(reconnectTimer);

                if (socket) {
                    socket.close();
                }

                setConnection(
                    "Access expired. Please log in again.",
                    false
                );

                setVisible("bookingChatForm", false);
                setVisible("serviceStatusForm", false);

                const chat = document.getElementById(
                    "chatMessages"
                );

                if (chat) {
                    chat.replaceChildren();
                }

                return;

            }

            if (!response.ok) {

                throw new Error("Unable to load tracking state.");

            }

            const data = await response.json();

            if (currentRequest !== requestNumber) {
                return;
            }

            renderTracking(data);

        } catch (error) {

            if (currentRequest === requestNumber) {

                setConnection(
                    "Unable to refresh. Retrying...",
                    false
                );

            }

        }

    }


    /* =====================================
       SERVICE STATUS UI
    ===================================== */

    function renderTracking(data) {

        const status = document.getElementById(
            "currentServiceStatus"
        );

        const allowedStatuses = [
            "confirmed",
            "in_progress",
            "completed",
            "cancelled"
        ];

        if (allowedStatuses.includes(data.status)) {

            status.className =
                "booking-badge " + data.status;

        }

        status.textContent = data.status_label;

        setText(
            "trackingUnreadCount",
            data.unread_count
        );

        setVisible(
            "serviceProgress",
            data.status !== "cancelled"
        );

        setVisible(
            "cancelledTrackingMessage",
            data.status === "cancelled"
        );

        const steps = [
            "confirmed",
            "in_progress",
            "completed"
        ];

        const currentIndex = steps.indexOf(data.status);

        document.querySelectorAll(
            "[data-progress-status]"
        ).forEach(function (element) {

            const stepIndex = steps.indexOf(
                element.dataset.progressStatus
            );

            element.classList.toggle(
                "done",
                currentIndex >= 0 &&
                stepIndex < currentIndex
            );

            element.classList.toggle(
                "current",
                currentIndex >= 0 &&
                stepIndex === currentIndex
            );

        });

        setVisible(
            "startServiceButton",
            data.can_start
        );

        setVisible(
            "completeServiceButton",
            data.can_complete
        );

        setVisible(
            "waitingForStart",
            data.waiting_for_start
        );

        setVisible(
            "serviceStatusForm",
            data.can_start || data.can_complete
        );

        setVisible(
            "bookingChatForm",
            data.can_send
        );

        setVisible(
            "chatClosedMessage",
            !data.can_send
        );

        renderHistory(data.history || []);

        renderMessages(data.messages || []);

        if (
            socket &&
            socket.readyState === WebSocket.OPEN
        ) {

            setConnection("Live connection active", true);

        } else {

            setConnection("Automatic refresh mode", false);

        }

    }


    /* =====================================
       SAFE HISTORY RENDERING
    ===================================== */

    function renderHistory(history) {

        const container = document.getElementById(
            "trackingHistory"
        );

        if (!container) {
            return;
        }

        container.replaceChildren();

        if (!history.length) {

            const empty = document.createElement("p");

            empty.className = "muted";

            empty.textContent =
                "No additional status updates yet.";

            container.appendChild(empty);

            return;

        }

        history.forEach(function (item) {

            const element = document.createElement("div");

            element.className = "history-event";

            const title = document.createElement("strong");

            title.textContent =
                `${item.old_status} → ${item.new_status}`;

            const remarks = document.createElement("p");

            remarks.textContent =
                item.remarks || "Status updated.";

            const time = document.createElement("small");

            time.textContent = item.created_at;

            element.append(title, remarks, time);

            container.appendChild(element);

        });

    }


    /* =====================================
       SAFE CHAT RENDERING
    ===================================== */

    function renderMessages(messages) {

        const container = document.getElementById(
            "chatMessages"
        );

        if (!container) {
            return;
        }

        const messageKey = messages.map(
            item => item.id
        ).join(",");

        if (messageKey === lastMessageKey) {
            return;
        }

        const nearBottom =
            container.scrollHeight -
            container.scrollTop -
            container.clientHeight < 80;

        const firstRender = lastMessageKey === null;

        lastMessageKey = messageKey;

        container.replaceChildren();

        if (!messages.length) {

            const empty = document.createElement("p");

            empty.className = "muted";

            empty.textContent =
                "Start a conversation about this booking.";

            container.appendChild(empty);

            return;

        }

        messages.forEach(function (item) {

            const element = document.createElement("article");

            element.className = "chat-message";

            if (item.is_mine) {

                element.classList.add("mine");

            }

            const sender = document.createElement("small");

            sender.textContent = item.is_mine
                ? "You"
                : item.sender;

            const text = document.createElement("p");

            // Never inject user messages using innerHTML.

            text.textContent = item.message;

            const time = document.createElement("time");

            time.textContent = item.created_at;

            element.append(sender, text, time);

            container.appendChild(element);

        });

        if (firstRender || nearBottom) {

            container.scrollTop =
                container.scrollHeight;

        }

    }


    /* =====================================
       AJAX STATUS AND CHAT SUBMISSION
    ===================================== */

    document.querySelectorAll(
        "form[data-live-form]"
    ).forEach(function (form) {

        form.addEventListener("submit", async function (event) {

            event.preventDefault();

            if (stopped || form.dataset.sending === "true") {

                return;

            }

            const formData = new FormData(form);

            if (
                event.submitter &&
                event.submitter.name
            ) {

                formData.set(
                    event.submitter.name,
                    event.submitter.value
                );

            }

            if (
                formData.get("new_status") === "completed" &&
                !window.confirm(
                    "Mark this vehicle service as completed?"
                )
            ) {

                return;

            }

            const feedbackId =
                form.id === "bookingChatForm"
                    ? "chatActionFeedback"
                    : "statusActionFeedback";

            const buttons = form.querySelectorAll(
                'button[type="submit"]'
            );

            form.dataset.sending = "true";

            buttons.forEach(button => {

                button.disabled = true;

            });

            setText(feedbackId, "Saving...");

            try {

                const response = await fetch(form.action, {

                    method: "POST",

                    credentials: "same-origin",

                    headers: {

                        "Accept": "application/json"

                    },

                    body: formData

                });

                if (
                    response.redirected ||
                    response.status === 403 ||
                    response.status === 404
                ) {

                    setText(
                        feedbackId,
                        "This action is no longer allowed."
                    );

                    await refreshTracking();

                    return;

                }

                const data = await response.json();

                setText(feedbackId, data.message);

                if (response.ok && data.success) {

                    form.reset();

                    await refreshTracking();

                }

            } catch (error) {

                setText(

                    feedbackId,

                    "Unable to confirm the action. " +
                    "Check the latest updates before retrying."

                );

                refreshTracking();

            } finally {

                form.dataset.sending = "false";

                buttons.forEach(button => {

                    button.disabled = false;

                });

            }

        });

    });


    /* =====================================
       INITIAL CONNECTION AND FALLBACK
    ===================================== */

    refreshTracking();

    connectSocket();

    // Fallback when Redis or WebSocket is unavailable,
    // and to reconcile updates missed during disconnects.

    pollingTimer = setInterval(
        refreshTracking,
        15000
    );


    window.addEventListener("pagehide", function () {

        stopped = true;

        clearTimeout(reconnectTimer);
        clearInterval(pollingTimer);

        if (socket) {

            socket.close();

        }

    });


    window.addEventListener("pageshow", function (event) {

        if (event.persisted) {

            window.location.reload();

        }

    });

});