
document.addEventListener("DOMContentLoaded", function () {

    const articleForm = document.getElementById("articleForm");
    const message = document.getElementById("message");

    if (!articleForm) {
        console.error("Article form not found!");
        return;
    }

    articleForm.addEventListener("submit", async function (event) {

        event.preventDefault();

        message.textContent = "Publishing article...";
        message.style.color = "blue";

        const articleData = {
            title: document.getElementById("title").value.trim(),
            category: document.getElementById("category").value,
            content: document.getElementById("content").value.trim(),
            image: document.getElementById("image").value.trim()
        };

        try {

            const response = await fetch("/api/articles", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(articleData)
            });

            const result = await response.json();

            if (response.ok) {

                message.textContent = "Article published successfully! ID: " + result.article_id;
                message.style.color = "green";

                articleForm.reset();

            } else {

                message.textContent = result.error || "Failed to publish article.";
                message.style.color = "red";

            }

        } catch (error) {

            message.textContent = "Unable to connect to server.";
            message.style.color = "red";

            console.error(error);

        }

    });

});
