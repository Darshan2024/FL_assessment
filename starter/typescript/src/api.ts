/**
 * A minimal HTTP wrapper so you can demo the service in a browser or with curl.
 *
 *   npm start
 *   curl -s localhost:8080/quote -H 'content-type: application/json' \
 *     -d '{"requested_at":"2026-09-08T15:00:00Z","shipping_method":"standard",
 *          "destination":{"country":"US","province":"CA","region":"AMER-West","postal_code":"94103"},
 *          "lines":[{"line_no":1,"sku":"ACC-003","quantity":1}]}'
 *
 * This works as-is. Extend it if you want, but the service logic is the
 * exercise — don't spend your two hours here.
 */
import { createServer } from "node:http";
import { quote } from "./service.ts";
import type { Cart } from "./data.ts";

createServer((req, res) => {
  if (req.method !== "POST" || req.url !== "/quote") {
    res.writeHead(404).end();
    return;
  }
  const chunks: Buffer[] = [];
  req.on("data", (c) => chunks.push(c as Buffer));
  req.on("end", () => {
    res.setHeader("content-type", "application/json");
    try {
      const cart = JSON.parse(Buffer.concat(chunks).toString()) as Cart;
      res.writeHead(200).end(JSON.stringify(quote(cart), null, 2));
    } catch (err) {
      res.writeHead(500).end(JSON.stringify({ error: String(err) }));
    }
  });
}).listen(8080, () => console.log("listening on http://localhost:8080/quote"));
