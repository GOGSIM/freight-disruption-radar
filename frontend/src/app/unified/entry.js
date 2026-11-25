import {mountUnified} from "./app.js";

// The single boot boundary. Participant 1's createMap / mountAnalytics are injected
// here after integration review; importing app.js itself never creates a map.
mountUnified(document, {measurePerformance: new URLSearchParams(location.search).get("measure") === "1"}).catch(error => {
  document.getElementById("u-route-status").textContent = error.message;
  document.getElementById("u-map-status").textContent = "Приложение не подключено к API.";
  document.getElementById("u-calculate").disabled = true;
});
