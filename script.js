document.addEventListener("DOMContentLoaded", function () {
    const dateInput = document.querySelector(
        'input[name="schedule_date"]'
    );

    if (dateInput) {
        const today = new Date();
        const localDate = new Date(
            today.getTime() - today.getTimezoneOffset() * 60000
        ).toISOString().split("T")[0];

        dateInput.min = localDate;
    }
});