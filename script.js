
document.addEventListener("DOMContentLoaded", function () {

    const searchInput = document.getElementById("searchInput");
    const clearSearch = document.getElementById("clearSearch");
    const filterButtons = document.querySelectorAll(".filter-btn");
    const categoryCards = document.querySelectorAll(".category-card");
    const articleCards = document.querySelectorAll(".article-card");
    const articleCount = document.getElementById("articleCount");
    const noResults = document.getElementById("noResults");
    const articleGrid = document.getElementById("articleGrid");

    let selectedCategory = "All";

    function filterArticles() {

        const searchText = searchInput.value.toLowerCase().trim();
        let visibleCount = 0;

        articleCards.forEach(function (card) {

            const title = card.querySelector("h3").textContent.toLowerCase();
            const description = card.querySelector("p").textContent.toLowerCase();
            const category = card.dataset.category;

            const matchesSearch =
                title.includes(searchText) ||
                description.includes(searchText) ||
                category.toLowerCase().includes(searchText);

            const matchesCategory =
                selectedCategory === "All" ||
                category === selectedCategory;

            if (matchesSearch && matchesCategory) {
                card.style.display = "";
                visibleCount++;
            } else {
                card.style.display = "none";
            }

        });

        articleCount.textContent = visibleCount + " ARTICLES";
        noResults.hidden = visibleCount !== 0;
    }

    searchInput.addEventListener("input", filterArticles);

    clearSearch.addEventListener("click", function () {
        searchInput.value = "";
        selectedCategory = "All";

        filterButtons.forEach(function (button) {
            button.classList.toggle(
                "active",
                button.dataset.filter === "All"
            );
        });

        filterArticles();
        searchInput.focus();
    });

    filterButtons.forEach(function (button) {
        button.addEventListener("click", function () {

            selectedCategory = button.dataset.filter;

            filterButtons.forEach(function (item) {
                item.classList.remove("active");
            });

            button.classList.add("active");
            filterArticles();

        });
    });

    categoryCards.forEach(function (card) {
        card.addEventListener("click", function () {

            selectedCategory = card.dataset.category;

            filterButtons.forEach(function (button) {
                button.classList.toggle(
                    "active",
                    button.dataset.filter === selectedCategory
                );
            });

            filterArticles();

            document.getElementById("articles").scrollIntoView({
                behavior: "smooth"
            });
        });
    });

    const menuToggle = document.getElementById("menuToggle");
    const navbar = document.getElementById("navbar");

    menuToggle.addEventListener("click", function () {
        navbar.classList.toggle("open");
    });

    navbar.querySelectorAll("a").forEach(function (link) {
        link.addEventListener("click", function () {
            navbar.classList.remove("open");
        });
    });

    filterArticles();

});
