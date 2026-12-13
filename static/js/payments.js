"use strict";
document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("checkoutForm");
    if (!form) return;
    const pay = document.getElementById("payNow");
    const refresh = document.getElementById("refreshPayment");
    const feedback = document.getElementById("paymentFeedback");
    const token = form.querySelector("input[name=csrfmiddlewaretoken]").value;
    let busy = false;
    let mustCheck = false;
    function say(message) { feedback.textContent = message; }
    function buttons(value) {
        busy = value;
        pay.disabled = busy || mustCheck;
        refresh.disabled = busy;
    }
    async function post(url, fields = {}) {
        const data = new FormData();
        data.append("csrfmiddlewaretoken", token);
        Object.entries(fields).forEach(([k, v]) => data.append(k, v));
        const response = await fetch(url, {
            method: "POST", body: data, credentials: "same-origin", cache: "no-store",
            headers: {Accept: "application/json"}
        });
        if (response.redirected || response.status === 403 || response.status === 404) {
            throw new Error("Access expired or unavailable. Reopen the payment page.");
        }
        const result = await response.json();
        if (!response.ok) throw new Error(result.error || "Payment needs verification.");
        return result;
    }
    function paid(result) {
        if (result.status === "paid") {
            window.location.assign(result.url);
            return true;
        }
        return false;
    }
    async function check() {
        if (busy) return;
        buttons(true);
        say("Checking Razorpay payment status...");
        try {
            const result = await post(form.dataset.refresh);
            if (paid(result)) return;
            mustCheck = result.status !== "unpaid";
            say(result.message || "Payment status updated.");
        } catch (error) {
            mustCheck = true;
            say(error.message + " Do not pay again until status is checked.");
        } finally { buttons(false); }
    }
    refresh.addEventListener("click", check);
    pay.addEventListener("click", async () => {
        if (busy || mustCheck) return;
        if (typeof window.Razorpay !== "function") {
            say("Razorpay Checkout could not load. Check internet connection and refresh.");
            return;
        }
        buttons(true);
        say("Preparing secure test checkout...");
        try {
            const order = await post(form.dataset.start);
            if (paid(order)) return;
            if (order.status !== "unpaid") {
                mustCheck = true;
                say(order.message || "Awaiting gateway confirmation.");
                buttons(false);
                return;
            }
            let handled = false;
            const checkout = new window.Razorpay({
                key: order.key, amount: order.amount, currency: order.currency,
                order_id: order.order_id, name: "eGarage (TEST)", description: order.description,
                config: { display: {
                    blocks: { supported: { name: "Pay securely", instruments: [{method:"upi"},{method:"card"},{method:"wallet"}] } },
                    sequence: ["block.supported"], preferences: {show_default_blocks: false}
                } },
                theme: {color: "#c2410c"},
                handler: async (response) => {
                    handled = true;
                    mustCheck = true;
                    buttons(true);
                    say("Verifying payment on server. Do not close or pay again.");
                    try {
                        const result = await post(form.dataset.verify, {
                            razorpay_order_id: response.razorpay_order_id,
                            razorpay_payment_id: response.razorpay_payment_id,
                            razorpay_signature: response.razorpay_signature
                        });
                        if (paid(result)) return;
                        say(result.message || "Payment pending. Check status.");
                    } catch (error) {
                        say(error.message + " Check payment status before retrying.");
                    } finally { buttons(false); }
                },
                modal: {ondismiss: () => {
                    if (handled) return;
                    mustCheck = true;
                    say("Checkout closed. Check payment status before retrying.");
                    buttons(false);
                }}
            });
            checkout.on("payment.failed", () => {
                // Razorpay may keep the modal open for an in-modal retry on the same order.
                say("Payment attempt failed. Check status after closing checkout.");
            });
            checkout.open();
        } catch (error) {
            mustCheck = true;
            say(error.message + " Check payment status before retrying.");
            buttons(false);
        }
    });
});
