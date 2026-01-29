document.getElementById("uploadForm").addEventListener("submit", function (event) {
    const name = document.getElementById("name").value;
    const loanAmount = document.getElementById("loan_amount").value;

    if (name.trim() === "" || loanAmount <= 0) {
        alert("Please enter valid information!");
        event.preventDefault();
    }
});
