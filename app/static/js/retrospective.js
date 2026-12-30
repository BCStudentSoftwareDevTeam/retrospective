
// Metric configuration

const metrics = [
    { key: "commits", title: "Commits" },
    { key: "issueSolved", title: "Issues Solved" },
    { key: "pullRequestsMergedByUser", title: "Pull Requests Merged" },
    { key: "issueCreated", title: "Issues Created" },
    { key: "pullRequestsReviewed", title: "Pull Requests Reviewed" }
];

let repositories = [];
let contributors = [];
let timezone = "America/New_York";

const charts = new Map();


// API requests

async function requestData(url, options = {}) {
    try {
        const data = await $.ajax({
            url: url,
            type: options.method || "GET",
            contentType: options.headers?.["Content-Type"],
            dataType: "json",
            data: options.body
        });

        if (!data || data.success === false) {
            throw new Error(
                data?.message || "Request failed."
            );
        }

        return data;

    } catch (error) {
        throw new Error(
            error.responseJSON?.message ||
            error.message ||
            `Request failed (${error.status}).`
        );
    }
}


async function loadRetrospectiveOptions() {
    const data = await requestData(
        "/api/retrospective/options"
    );

    const selectedRepositories = new Set(
        getSelectedRepositories()
    );

    const excludedUsers = new Set(
        getExcludedUsers()
    );

    const existingUsers = new Set(
        contributors.map(user => user.githubId)
    );

    repositories = data.repositories;
    contributors = data.contributors;
    timezone = data.timezone;

    populateRepositories();
    populateContributors();

    document.querySelectorAll(
        'input[name="repositories"]'
    ).forEach(input => {
        input.checked = selectedRepositories.has(input.value);
    });

    document.querySelectorAll(
        'input[name="excludedUsers"]'
    ).forEach(input => {
        if (existingUsers.has(input.value)) {
            input.checked = excludedUsers.has(input.value);
        }
    });

    updateRepositoryCount();
    updateContributorCount();

    return data;
}

async function monitorGitHubSync() {
    const syncButton = document.getElementById(
        "syncGitHubButton"
    );

    const generateButton = document.getElementById(
        "generateButton"
    );

    const data = await loadRetrospectiveOptions();

    generateButton.disabled =
        !repositories.length || !contributors.length;

    if (data.syncFailed) {
        syncButton.disabled = false;
        syncButton.textContent = "Retry GitHub Sync";

        showError("GitHub synchronization failed.");

        return;
    }

    if (data.syncing) {
        syncButton.disabled = true;
        syncButton.textContent = "Synchronizing GitHub...";

        setTimeout(() => {
            monitorGitHubSync().catch(error => {
                showError(error.message);

                syncButton.disabled = false;
                syncButton.textContent = "Sync GitHub Data";
            });
        }, 3000);

    } else {
        syncButton.disabled = false;
        syncButton.textContent = "Sync GitHub Data";
    }
}

async function syncGitHubData() {
    await requestData("/api/github/sync", {
        method: "POST"
    });

    await loadRetrospectiveOptions();
}


// General utilities

function escapeHTML(value) {
    const element = document.createElement("span");
    element.textContent = String(value);

    return element.innerHTML;
}


function getCheckedValues(name) {
    return Array.from(
        document.querySelectorAll(
            `input[name="${name}"]:checked`
        )
    ).map(input => input.value);
}


function setCheckedValues(name, checked) {
    document.querySelectorAll(
        `input[name="${name}"]`
    ).forEach(input => {
        input.checked = checked;
    });
}


function showError(message) {
    const error = document.getElementById("formError");

    error.textContent = message;
    error.classList.remove("d-none");
}


function clearError() {
    document.getElementById("formError")
        .classList.add("d-none");
}


// Reusable checkbox component

function createCheckbox({
    id,
    name,
    value,
    label,
    checked = false
}) {
    const wrapper = document.createElement("div");
    wrapper.className = "form-check selection-item py-1";

    const input = document.createElement("input");

    input.type = "checkbox";
    input.className = "form-check-input";
    input.id = id;
    input.name = name;
    input.value = value;
    input.checked = checked;

    const labelElement = document.createElement("label");

    labelElement.className = "form-check-label text-break";
    labelElement.htmlFor = id;
    labelElement.textContent = label;

    wrapper.append(input, labelElement);

    return wrapper;
}


// Repository selection

function populateRepositories() {
    const container = document.getElementById("repositoryList");

    container.replaceChildren();

    repositories.forEach(repository => {
        const checkbox = createCheckbox({
            id: `repository-${repository.githubId}`,
            name: "repositories",
            value: repository.githubId,
            label: repository.name
        });

        container.appendChild(checkbox);
    });

    filterSelectionList(
        "repositoryList",
        document.getElementById("repositorySearch").value
    );

    updateRepositoryCount();
}


function getSelectedRepositories() {
    return getCheckedValues("repositories");
}


function updateRepositoryCount() {
    const selected = getSelectedRepositories().length;

    document.getElementById("repositoryCount").textContent =
        `${selected} of ${repositories.length} repositories selected`;
}


// Contributor selection

function populateContributors() {
    const container = document.getElementById("contributorList");

    container.replaceChildren();

    contributors.forEach(user => {
        const checkbox = createCheckbox({
            id: `user-${user.githubId}`,
            name: "excludedUsers",
            value: user.githubId,
            label: user.username,
            checked: Boolean(user.defaultExcluded)
        });

        container.appendChild(checkbox);
    });

    filterSelectionList(
        "contributorList",
        document.getElementById("contributorSearch").value
    );

    updateContributorCount();
}


function getExcludedUsers() {
    return getCheckedValues("excludedUsers");
}


function updateContributorCount() {
    const excluded = getExcludedUsers().length;
    const included = contributors.length - excluded;

    document.getElementById("contributorCount").textContent =
        `${included} included, ${excluded} excluded`;
}


// Search repositories and contributors

function filterSelectionList(containerId, query) {
    const search = query.trim().toLowerCase();

    document.querySelectorAll(
        `#${containerId} .selection-item`
    ).forEach(item => {
        const label = item.textContent.toLowerCase();

        item.classList.toggle(
            "d-none",
            !label.includes(search)
        );
    });
}


// Statistical calculations

function calculateStatistics(results, key) {
    const values = results
        .map(user => Number(user[key] ?? 0))
        .sort((a, b) => a - b);

    const count = values.length;

    if (!count) {
        return {
            total: 0,
            average: 0,
            median: 0,
            standardDeviation: 0,
            minimum: 0,
            maximum: 0
        };
    }

    const total = values.reduce(
        (sum, value) => sum + value,
        0
    );

    const average = total / count;

    const middle = Math.floor(count / 2);

    const median = count % 2
        ? values[middle]
        : (values[middle - 1] + values[middle]) / 2;

    const variance = values.reduce(
        (sum, value) => sum + Math.pow(value - average, 2),
        0
    ) / count;

    return {
        total,
        average,
        median,
        standardDeviation: Math.sqrt(variance),
        minimum: values[0],
        maximum: values[count - 1]
    };
}


function sortContributors(results, key) {
    return [...results].sort((a, b) => {
        return Number(b[key] ?? 0) - Number(a[key] ?? 0)
            || a.username.localeCompare(b.username);
    });
}


// Statistics cards

function createStatisticsCards(stats) {
    const values = [
        ["Total", stats.total],
        ["Average", stats.average.toFixed(1)],
        ["Median", stats.median.toFixed(1)],
        ["Std. Deviation", stats.standardDeviation.toFixed(1)],
        ["Minimum", stats.minimum],
        ["Maximum", stats.maximum]
    ];

    return values.map(([label, value]) => `
        <div class="col-6 col-md-4 col-lg-2">

            <div class="border rounded p-3 h-100">

                <div class="small text-secondary">
                    ${label}
                </div>

                <div class="fs-3 fw-semibold text-ssdt">
                    ${value}
                </div>

            </div>

        </div>
    `).join("");
}


// Top three contributors

function createTopContributors(results, key) {
    const topThree = sortContributors(results, key)
        .filter(user => user[key] > 0)
        .slice(0, 3);

    if (!topThree.length) {
        return `
            <p class="text-secondary mb-0">
                No recorded contributions.
            </p>
        `;
    }

    return topThree.map((user, index) => `
        <div class="d-flex align-items-center gap-3 border-bottom py-3">

            <span class="text-secondary">
                ${String(index + 1).padStart(2, "0")}
            </span>

            <span class="fw-medium text-break">
                ${escapeHTML(user.username)}
            </span>

            <span class="ms-auto fw-semibold">
                ${Number(user[key] ?? 0)}
            </span>

        </div>
    `).join("");
}


// Contributor breakdown table

function createContributorTable(results, key, average) {
    const sorted = sortContributors(results, key);

    return `
        <div class="table-responsive">

            <table class="table table-hover align-middle mb-0">

                <thead class="table-light">

                    <tr>
                        <th scope="col">Rank</th>
                        <th scope="col">Contributor</th>
                        <th scope="col" class="text-end">Count</th>
                        <th scope="col" class="text-end">From Average</th>
                    </tr>

                </thead>

                <tbody>

                    ${sorted.map((user, index) => {
                        const count = Number(user[key] ?? 0);
                        const difference = count - average;

                        return `
                            <tr>

                                <td>
                                    ${index + 1}
                                </td>

                                <td>
                                    ${escapeHTML(user.username)}
                                </td>

                                <td class="text-end">
                                    ${count}
                                </td>

                                <td class="text-end">
                                    ${difference > 0 ? "+" : ""}${difference.toFixed(1)}
                                </td>

                            </tr>
                        `;
                    }).join("")}

                </tbody>

            </table>

        </div>
    `;
}


// Metric accordion

function createAccordion(metric, results, index) {
    const stats = calculateStatistics(results, metric.key);

    const accordion = document.createElement("div");

    accordion.className =
        "accordion-item mb-3 border rounded overflow-hidden";

    const chartHeight = Math.max(
        280,
        results.length * 38 + 70
    );

    accordion.innerHTML = `
        <h2 class="accordion-header"
            id="heading-${metric.key}">

            <button class="accordion-button ${index === 0 ? "" : "collapsed"}"
                    type="button"
                    data-bs-toggle="collapse"
                    data-bs-target="#collapse-${metric.key}"
                    aria-expanded="${index === 0}"
                    aria-controls="collapse-${metric.key}">

                ${metric.title}

                <span class="ms-auto me-3 fw-semibold">
                    ${stats.total}
                </span>

            </button>

        </h2>

        <div id="collapse-${metric.key}"
             class="accordion-collapse collapse ${index === 0 ? "show" : ""}"
             aria-labelledby="heading-${metric.key}">

            <div class="accordion-body">

                <!-- Statistics -->

                <div class="row g-3 mb-4">

                    ${createStatisticsCards(stats)}

                </div>

                <!-- Top Contributors -->

                <h3 class="fs-6 fw-semibold mb-3">
                    Top Three Contributors
                </h3>

                <div class="mb-4">

                    ${createTopContributors(results, metric.key)}

                </div>

                <!-- Bar Chart -->

                <h3 class="fs-6 fw-semibold mb-3">
                    Contribution by Developer
                </h3>

                <div class="chart-container position-relative w-100"
                     style="height: ${chartHeight}px">

                    <canvas id="bar-${metric.key}"
                            role="img"
                            aria-label="${metric.title} by contributor">
                    </canvas>

                </div>

                <div class="small text-secondary text-center mt-2 mb-4">

                    <span class="average-indicator me-2"></span>

                    Team Average: ${stats.average.toFixed(1)}

                </div>

                <hr class="my-4">

                <!-- Contributor Breakdown -->

                <h3 class="fs-6 fw-semibold mb-3">
                    Contributor Breakdown
                </h3>

                ${createContributorTable(
                    results,
                    metric.key,
                    stats.average
                )}

            </div>

        </div>
    `;

    return accordion;
}


// Horizontal bar chart

function createBarChart(metric, results) {
    const sorted = sortContributors(results, metric.key);
    const stats = calculateStatistics(results, metric.key);

    const chartId = `bar-${metric.key}`;

    const chart = new Chart(
        document.getElementById(chartId),
        {
            type: "bar",

            data: {
                labels: sorted.map(
                    user => user.username
                ),

                datasets: [{
                    label: metric.title,

                    data: sorted.map(
                        user => Number(user[metric.key] ?? 0)
                    ),

                    backgroundColor: "#253C6D",
                    borderRadius: 2,
                    maxBarThickness: 26
                }]
            },

            options: {
                indexAxis: "y",
                responsive: true,
                maintainAspectRatio: false,

                scales: {
                    x: {
                        beginAtZero: true,
                        suggestedMax: 1,
                        grace: "10%",

                        ticks: {
                            precision: 0
                        },

                        title: {
                            display: true,
                            text: metric.title
                        }
                    },

                    y: {
                        grid: {
                            display: false
                        },

                        ticks: {
                            autoSkip: false
                        }
                    }
                },

                plugins: {
                    legend: {
                        display: false
                    },

                    tooltip: {
                        callbacks: {
                            afterLabel: context => {
                                const difference =
                                    context.parsed.x - stats.average;

                                const prefix =
                                    difference > 0 ? "+" : "";

                                return `From average: ${prefix}${difference.toFixed(1)}`;
                            }
                        }
                    },

                    annotation: {
                        annotations: {
                            averageLine: {
                                type: "line",
                                scaleID: "x",
                                value: stats.average,
                                borderColor: "#B77932",
                                borderWidth: 2,
                                borderDash: [6, 4],
                                drawTime: "afterDatasetsDraw"
                            }
                        }
                    }
                }
            }
        }
    );

    charts.set(chartId, chart);
}


// Overall sprint summary

function renderSprintSummary(results, selectedRepositories) {
    const summary = [
        ["Repositories", selectedRepositories.length],
        ["Contributors", results.length],

        ...metrics.map(metric => [
            metric.title,
            calculateStatistics(results, metric.key).total
        ])
    ];

    document.getElementById("sprintSummary").innerHTML =
        summary.map(([label, value]) => `
            <div class="col-6 col-md-4 col-lg">

                <div class="card p-3 h-100">

                    <div class="small text-secondary">
                        ${label}
                    </div>

                    <div class="fs-3 fw-semibold text-ssdt">
                        ${value}
                    </div>

                </div>

            </div>
        `).join("");
}


// Render retrospective results

function renderRetrospective(
    results,
    sprintName,
    startDateTime,
    endDateTime,
    selectedRepositories,
    excludedUsers
) {
    // Remove previously generated charts.

    charts.forEach(chart => chart.destroy());
    charts.clear();

    const accordionContainer = document.getElementById(
        "retrospectiveAccordion"
    );

    accordionContainer.replaceChildren();

    const repositoryNames = repositories
        .filter(repository =>
            selectedRepositories.includes(repository.githubId)
        )
        .map(repository => repository.name);

    document.getElementById("reportTitle").textContent =
        sprintName;

    document.getElementById("reportDateRange").textContent =
        `${startDateTime.replace("T", " ")} — ` +
        `${endDateTime.replace("T", " ")} (${timezone})`;

    document.getElementById("reportRepositories").textContent =
        `Repositories: ${repositoryNames.join(", ")}`;

    document.getElementById("reportContributors").textContent =
        `${results.length} contributors included, ${excludedUsers.length} excluded`;

    document.getElementById("reportDataSource").textContent =
        "Combined activity across selected repositories.";

    renderSprintSummary(
        results,
        selectedRepositories
    );

    document.getElementById("resultsSection")
        .classList.remove("d-none");

    metrics.forEach((metric, index) => {
        const accordion = createAccordion(
            metric,
            results,
            index
        );

        accordionContainer.appendChild(accordion);

        const collapse = accordion.querySelector(
            ".accordion-collapse"
        );

        function initializeChart() {
            const chartId = `bar-${metric.key}`;

            if (!charts.has(chartId)) {
                createBarChart(metric, results);
            } else {
                charts.get(chartId).resize();
            }
        }

        // Initialize charts when their accordion becomes visible.

        collapse.addEventListener(
            "shown.bs.collapse",
            initializeChart
        );

        // The first accordion is expanded by default.

        if (index === 0) {
            initializeChart();
        }
    });
}


// Generate retrospective

async function generateRetrospective(event) {
    event.preventDefault();

    clearError();

    const sprintName = document.getElementById(
        "sprintName"
    ).value.trim();

    const startDateTime = document.getElementById(
        "startDateTime"
    ).value;

    const endDateTime = document.getElementById(
        "endDateTime"
    ).value;

    const selectedRepositories = getSelectedRepositories();
    const excludedUsers = getExcludedUsers();

    // Form validation

    if (!sprintName) {
        showError("Enter a sprint name.");
        return;
    }

    if (!startDateTime || !endDateTime) {
        showError("Select a start and end date.");
        return;
    }

    if (startDateTime >= endDateTime) {
        showError("The end date must be after the start date.");
        return;
    }

    if (!selectedRepositories.length) {
        showError("Select at least one repository.");
        return;
    }

    if (excludedUsers.length === contributors.length) {
        showError("At least one contributor must be included.");
        return;
    }

    const generateButton = document.getElementById(
        "generateButton"
    );

    const syncButton = document.getElementById(
        "syncGitHubButton"
    );

    const loadingSection = document.getElementById(
        "loadingSection"
    );

    const resultsSection = document.getElementById(
        "resultsSection"
    );

    generateButton.disabled = true;
    syncButton.disabled = true;

    generateButton.textContent = "Generating...";

    loadingSection.classList.remove("d-none");
    resultsSection.classList.add("d-none");

    try {
        const data = await requestData(
            "/api/sprint/generate",
            {
                method: "POST",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({
                    sprintName,
                    startDateTime,
                    endDateTime,
                    repositories: selectedRepositories,
                    excludedUsers
                })
            }
        );

        timezone = data.timezone;

        renderRetrospective(
            data.results,
            data.sprintName,
            data.startDateTime,
            data.endDateTime,
            data.repositories.map(
                repository => repository.githubId
            ),
            data.excludedUsers
        );

        resultsSection.scrollIntoView({
            behavior: "smooth"
        });

    } catch (error) {
        showError(error.message);

        document.getElementById("formError")
            .scrollIntoView({
                behavior: "smooth",
                block: "center"
            });

    } finally {
        generateButton.disabled = false;
        syncButton.disabled = false;

        generateButton.textContent =
            "Generate Retrospective";

        loadingSection.classList.add("d-none");
    }
}


// Manual GitHub synchronization

async function handleGitHubSync() {
    clearError();

    const syncButton = document.getElementById(
        "syncGitHubButton"
    );

    const generateButton = document.getElementById(
        "generateButton"
    );

    syncButton.disabled = true;
    generateButton.disabled = true;

    syncButton.textContent = "Synchronizing...";

    // Preserve existing selections during synchronization.

    const selectedRepositories = new Set(
        getSelectedRepositories()
    );

    const excludedUsers = new Set(
        getExcludedUsers()
    );

    const existingUsers = new Set(
        contributors.map(user => user.githubId)
    );

    try {
        await syncGitHubData();

        document.querySelectorAll(
            'input[name="repositories"]'
        ).forEach(input => {
            input.checked = selectedRepositories.has(input.value);
        });

        document.querySelectorAll(
            'input[name="excludedUsers"]'
        ).forEach(input => {
            if (existingUsers.has(input.value)) {
                input.checked = excludedUsers.has(input.value);
            }
        });

        updateRepositoryCount();
        updateContributorCount();

    } catch (error) {
        showError(error.message);

    } finally {
        syncButton.disabled = false;

        generateButton.disabled =
            !repositories.length || !contributors.length;

        syncButton.textContent = "Sync GitHub Data";
    }
}


// Event listeners and initial data loading

document.addEventListener("DOMContentLoaded", async () => {

    const generateButton = document.getElementById(
        "generateButton"
    );

    const syncButton = document.getElementById(
        "syncGitHubButton"
    );

    generateButton.disabled = true;
    syncButton.disabled = true;


    // Repository selection

    document.getElementById("repositoryList")
        .addEventListener(
            "change",
            updateRepositoryCount
        );

    document.getElementById("selectAllRepositories")
        .addEventListener("click", () => {
            setCheckedValues("repositories", true);
            updateRepositoryCount();
        });

    document.getElementById("clearRepositories")
        .addEventListener("click", () => {
            setCheckedValues("repositories", false);
            updateRepositoryCount();
        });


    // Repository search

    document.getElementById("repositorySearch")
        .addEventListener("input", event => {
            filterSelectionList(
                "repositoryList",
                event.target.value
            );
        });


    // Contributor exclusions

    document.getElementById("contributorList")
        .addEventListener(
            "change",
            updateContributorCount
        );

    document.getElementById("clearExclusions")
        .addEventListener("click", () => {
            setCheckedValues("excludedUsers", false);
            updateContributorCount();
        });

    document.getElementById("resetExclusions")
        .addEventListener("click", () => {
            document.getElementById(
                "contributorSearch"
            ).value = "";

            populateContributors();
        });


    // Contributor search

    document.getElementById("contributorSearch")
        .addEventListener("input", event => {
            filterSelectionList(
                "contributorList",
                event.target.value
            );
        });


    // GitHub synchronization

    syncButton.addEventListener(
        "click",
        handleGitHubSync
    );


    // Retrospective submission

    document.getElementById("retrospectiveForm")
        .addEventListener(
            "submit",
            generateRetrospective
        );


    // Initial data loading

    try {
        await monitorGitHubSync();
    
    } catch (error) {
        showError(error.message);
    
        syncButton.disabled = false;
        syncButton.textContent = "Sync GitHub Data";
    }
});
