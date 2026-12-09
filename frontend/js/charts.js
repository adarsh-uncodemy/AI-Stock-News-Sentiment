/**
 * Chart.js helpers for distribution (donut) and trend (stacked bar / line).
 * Charts are destroyed and recreated when filters change to avoid memory leaks.
 */

const COLORS = {
  positive: "#16a34a",
  neutral: "#ca8a04",
  negative: "#dc2626",
};

let distributionChart = null;
let trendChart = null;

/**
 * @param {HTMLCanvasElement} canvas
 * @param {Array<{label:string, count:number, percentage:number}>} distribution
 */
function renderDistributionChart(canvas, distribution) {
  if (distributionChart) {
    distributionChart.destroy();
    distributionChart = null;
  }
  if (!canvas || !distribution || distribution.every((d) => d.count === 0)) {
    return;
  }

  const labels = distribution.map((d) => d.label);
  const data = distribution.map((d) => d.count);
  const bg = labels.map((l) => COLORS[l] || "#94a3b8");

  distributionChart = new Chart(canvas, {
    type: "doughnut",
    data: {
      labels: labels.map((l) => l.charAt(0).toUpperCase() + l.slice(1)),
      datasets: [
        {
          data,
          backgroundColor: bg,
          borderWidth: 2,
          borderColor: "#fff",
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          position: "bottom",
          labels: { boxWidth: 12, padding: 14, font: { size: 12 } },
        },
        tooltip: {
          callbacks: {
            label(ctx) {
              const item = distribution[ctx.dataIndex];
              return `${item.label}: ${item.count} (${item.percentage}%)`;
            },
          },
        },
      },
    },
  });
}

/**
 * @param {HTMLCanvasElement} canvas
 * @param {Array<{date:string, positive:number, neutral:number, negative:number}>} trend
 */
function renderTrendChart(canvas, trend) {
  if (trendChart) {
    trendChart.destroy();
    trendChart = null;
  }
  if (!canvas || !trend || trend.length === 0) {
    return;
  }

  const labels = trend.map((t) => t.date);
  trendChart = new Chart(canvas, {
    type: "bar",
    data: {
      labels,
      datasets: [
        {
          label: "Positive",
          data: trend.map((t) => t.positive),
          backgroundColor: COLORS.positive,
          stack: "s",
        },
        {
          label: "Neutral",
          data: trend.map((t) => t.neutral),
          backgroundColor: COLORS.neutral,
          stack: "s",
        },
        {
          label: "Negative",
          data: trend.map((t) => t.negative),
          backgroundColor: COLORS.negative,
          stack: "s",
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: {
        x: {
          stacked: true,
          ticks: { maxRotation: 45, font: { size: 11 } },
        },
        y: {
          stacked: true,
          beginAtZero: true,
          ticks: { stepSize: 1, font: { size: 11 } },
        },
      },
      plugins: {
        legend: {
          position: "bottom",
          labels: { boxWidth: 12, padding: 14, font: { size: 12 } },
        },
      },
    },
  });
}

window.SentimentCharts = {
  renderDistributionChart,
  renderTrendChart,
};
