// Medición de sobrecarga (OE4/H4): misma carga en C0 (sin OTel) y C1 (con OTel). Descarta 2 min de calentamiento.
import http from "k6/http";

const URL = __ENV.URL_TRANSFERENCIAS || "http://transferencias:8000";
export const options = {
  scenarios: {
    calentamiento: { executor: "constant-arrival-rate", rate: 50, timeUnit: "1s", duration: "2m", preAllocatedVUs: 20, maxVUs: 200, tags: { fase: "calentamiento" } },
    medicion: { executor: "constant-arrival-rate", rate: 50, timeUnit: "1s", duration: "10m", startTime: "2m", preAllocatedVUs: 20, maxVUs: 200, tags: { fase: "medicion" } },
  },
  summaryTrendStats: ["avg", "p(50)", "p(95)", "p(99)", "max"],
};
function cuenta() { return "C" + String(Math.floor(Math.random() * 1000) + 1).padStart(4, "0"); }
export default function () {
  http.post(`${URL}/transferencias`, JSON.stringify({ origen: cuenta(), destino: cuenta(), monto: 10 }), { headers: { "Content-Type": "application/json" } });
}
