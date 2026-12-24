import React from "react";
import { formatEmotion } from "../components/EmotionDisplay";
import { Line, Doughnut, Bar, Radar } from "react-chartjs-2";

import {
  Chart as ChartJS,
  LineElement,
  BarElement,
  ArcElement,
  RadialLinearScale,
  CategoryScale,
  LinearScale,
  PointElement,
  Tooltip,
  Legend,
  Filler,
} from "chart.js";

ChartJS.register(
  LineElement,
  BarElement,
  ArcElement,
  RadialLinearScale,
  CategoryScale,
  LinearScale,
  PointElement,
  Tooltip,
  Legend,
  Filler
);

const moodIndexMap = {
  angry: 1,
  disgust: 2,
  fear: 3,
  happy: 4,
  neutral: 5,
  sad: 6,
  surprise: 7,
};

const STUDIO_SERIES = [
  "#D97736", // Warm studio amber (lead)
  "#E5A93C", // Ochre
  "#8B9BB4", // Slate
  "#4CC38A", // Sage
  "#C96A5B", // Terracotta
  "#A8A49B", // Warm taupe
  "#6B6E78", // Steel
];

const GRID_COLOR = "rgba(244, 241, 234, 0.06)";
const TICK_COLOR = "#928E86";
const MONO_FONT = { family: "JetBrains Mono, monospace", size: 11 };

function MoodCharts({ analyticsData }) {
  const timelineLabels = analyticsData.timeline.map((i) => i.date);
  const timelineMoods = analyticsData.timeline.map((i) => i.mood);

  const distributionLabels = Object.keys(analyticsData.distribution);
  const formattedLabels = distributionLabels.map((l) => formatEmotion(l));
  const distributionValues = Object.values(analyticsData.distribution);

  const timelineNumerical = timelineMoods.map((m) => moodIndexMap[m] || 0);

  return (
    <div className="gs-charts-container">
      {/* LEAD CHART — Full-width Timeline */}
      <div className="chart-box chart-box-wide">
        <h3>Mood timeline</h3>
        <div className="chart-canvas-wrap">
          <Line
            data={{
              labels: timelineLabels,
              datasets: [
                {
                  label: "Mood",
                  data: timelineNumerical,
                  borderColor: "#D97736",
                  backgroundColor: "rgba(217, 119, 54, 0.14)",
                  tension: 0.35,
                  borderWidth: 2,
                  pointRadius: 4,
                  pointHoverRadius: 6,
                  pointBackgroundColor: "#F4F1EA",
                  pointBorderColor: "#D97736",
                  pointBorderWidth: 2,
                  fill: true,
                },
              ],
            }}
            options={{
              responsive: true,
              maintainAspectRatio: false,
              plugins: {
                legend: { display: false },
                tooltip: {
                  backgroundColor: "#0B0B0C",
                  borderColor: "rgba(244, 241, 234, 0.16)",
                  borderWidth: 1,
                  titleColor: "#A8A49B",
                  bodyColor: "#F4F1EA",
                  callbacks: {
                    label: (ctx) => formatEmotion(timelineMoods[ctx.dataIndex]),
                  },
                },
              },
              scales: {
                x: {
                  grid: { color: GRID_COLOR },
                  ticks: { color: TICK_COLOR, font: MONO_FONT },
                },
                y: {
                  min: 0,
                  max: 7,
                  grid: { color: GRID_COLOR },
                  ticks: {
                    stepSize: 1,
                    color: TICK_COLOR,
                    font: MONO_FONT,
                    callback: (value) => {
                      const entry = Object.entries(moodIndexMap).find(
                        ([, index]) => index === value
                      );
                      return entry ? formatEmotion(entry[0]) : "";
                    },
                  },
                },
              },
            }}
          />
        </div>
      </div>

      {/* BAR CHART */}
      <div className="chart-box">
        <h3>Weekly mood frequency</h3>
        <div className="chart-canvas-wrap">
          <Bar
            data={{
              labels: formattedLabels,
              datasets: [
                {
                  label: "Count",
                  data: distributionValues,
                  backgroundColor: STUDIO_SERIES,
                  borderRadius: 6,
                  borderWidth: 0,
                },
              ],
            }}
            options={{
              responsive: true,
              maintainAspectRatio: false,
              plugins: {
                legend: { display: false },
                tooltip: {
                  backgroundColor: "#0B0B0C",
                  borderColor: "rgba(244, 241, 234, 0.16)",
                  borderWidth: 1,
                  bodyColor: "#F4F1EA",
                  callbacks: {
                    label: (ctx) => `${formattedLabels[ctx.dataIndex]}: ${ctx.raw}`,
                  },
                },
              },
              scales: {
                x: {
                  grid: { display: false },
                  ticks: { color: TICK_COLOR, font: MONO_FONT },
                },
                y: {
                  beginAtZero: true,
                  grid: { color: GRID_COLOR },
                  ticks: {
                    color: TICK_COLOR,
                    font: MONO_FONT,
                    precision: 0,
                  },
                },
              },
            }}
          />
        </div>
      </div>

      {/* DOUGHNUT CHART */}
      <div className="chart-box">
        <h3>Mood distribution</h3>
        <div className="chart-canvas-wrap">
          <Doughnut
            data={{
              labels: formattedLabels,
              datasets: [
                {
                  data: distributionValues,
                  backgroundColor: STUDIO_SERIES,
                  borderColor: "#222226",
                  borderWidth: 2,
                },
              ],
            }}
            options={{
              responsive: true,
              maintainAspectRatio: false,
              cutout: "66%",
              plugins: {
                legend: {
                  position: "bottom",
                  labels: {
                    color: "#A8A49B",
                    boxWidth: 10,
                    boxHeight: 10,
                    usePointStyle: true,
                    pointStyle: "circle",
                    font: { family: "Satoshi, sans-serif", size: 12 },
                  },
                },
                tooltip: {
                  backgroundColor: "#0B0B0C",
                  borderColor: "rgba(244, 241, 234, 0.16)",
                  borderWidth: 1,
                  bodyColor: "#F4F1EA",
                },
              },
            }}
          />
        </div>
      </div>

      {/* RADAR CHART */}
      <div className="chart-box chart-box-wide">
        <h3>Mood intensity (radar)</h3>
        <div className="chart-canvas-wrap">
          <Radar
            data={{
              labels: formattedLabels,
              datasets: [
                {
                  label: "Frequency",
                  data: distributionValues,
                  backgroundColor: "rgba(217, 119, 54, 0.16)",
                  borderColor: "#D97736",
                  borderWidth: 2,
                  pointBackgroundColor: "#F4F1EA",
                  pointBorderColor: "#D97736",
                  pointRadius: 3,
                },
              ],
            }}
            options={{
              responsive: true,
              maintainAspectRatio: false,
              plugins: {
                legend: { display: false },
                tooltip: {
                  backgroundColor: "#0B0B0C",
                  borderColor: "rgba(244, 241, 234, 0.16)",
                  borderWidth: 1,
                  bodyColor: "#F4F1EA",
                },
              },
              scales: {
                r: {
                  beginAtZero: true,
                  grid: { color: GRID_COLOR },
                  angleLines: { color: GRID_COLOR },
                  pointLabels: { color: "#A8A49B", font: { size: 12 } },
                  ticks: {
                    color: TICK_COLOR,
                    backdropColor: "transparent",
                    font: MONO_FONT,
                    precision: 0,
                  },
                },
              },
            }}
          />
        </div>
      </div>
    </div>
  );
}

export default MoodCharts;
