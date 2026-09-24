// Carga de fondo durante el experimento: tasa constante de transferencias (perfil declarado en la tesis).
import http from "k6/http";
import { check, sleep } from "k6";

const URL = __ENV.URL_TRANSFERENCIAS || "http://transferencias:8000";
const TASA = Number(__ENV.TASA || 50);          // solicitudes por segundo
const DURACION = __ENV.DURACION || "10m";

export const options = {
  scenarios: {
    transferencias: {
      executor: "constant-arrival-rate",
      rate: TASA, timeUnit: "1s", duration: DURACION,
      preAllocatedVUs: 20, maxVUs: 200,
    },
  },
  thresholds: { http_req_failed: ["rate<0.9"] },   // no aborta con fallas inyectadas; sólo informa
};

function cuenta() { return "C" + String(Math.floor(Math.random() * 1000) + 1).padStart(4, "0"); }

export default function () {
  const cuerpo = JSON.stringify({ origen: cuenta(), destino: cuenta(), monto: Math.round(Math.random() * 200 + 1) });
  const r = http.post(`${URL}/transferencias`, cuerpo, { headers: { "Content-Type": "application/json" } });
  check(r, { "respuesta recibida": (x) => x.status !== 0 });
}
