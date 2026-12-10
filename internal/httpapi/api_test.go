package httpapi

import (
	"bufio"
	"context"
	"encoding/json"
	"example.com/digital-asset-simulator/internal/engine"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func TestAPI(t *testing.T) {
	e := engine.New(engine.DefaultConfig(), "test")
	_ = e.Snapshot([]engine.InputLevel{{Price: 5999900, Quantity: 10000000}}, []engine.InputLevel{{Price: 6000100, Quantity: 10000000}})
	h := Handler(e, "secret")
	for _, tc := range []struct {
		method, path, body, token string
		status                    int
	}{{"GET", "/healthz", "", "", 200}, {"GET", "/", "", "", 200}, {"GET", "/api/state", "", "", 200}, {"POST", "/api/orders", `{}`, "", 401}, {"POST", "/api/orders", `{"unknown":1}`, "secret", 400}, {"POST", "/api/orders", `{} {}`, "secret", 400}, {"POST", "/api/risk/halt", `{}`, "secret", 400}, {"POST", "/api/orders/missing/cancel", `{}`, "secret", 404}, {"POST", "/api/orders", `{"client_order_id":"a","product":"BTC-USD","side":"buy","type":"market","quantity":"0.01"}`, "secret", 200}, {"POST", "/api/orders", `{"client_order_id":"a","product":"BTC-USD","side":"buy","type":"market","quantity":"0.02"}`, "secret", 409}} {
		t.Run(tc.path+tc.body, func(t *testing.T) {
			r := httptest.NewRequest(tc.method, tc.path, strings.NewReader(tc.body))
			if tc.token != "" {
				r.Header.Set("Authorization", "Bearer "+tc.token)
			}
			w := httptest.NewRecorder()
			h.ServeHTTP(w, r)
			if w.Code != tc.status {
				t.Fatal(w.Code, w.Body.String())
			}
		})
	}
	r := httptest.NewRequest("POST", "/api/risk/halt", strings.NewReader(`{"enabled":true}`))
	r.Header.Set("Origin", "https://untrusted.invalid")
	r.Header.Set("Authorization", "Bearer secret")
	w := httptest.NewRecorder()
	h.ServeHTTP(w, r)
	if w.Code != 403 {
		t.Fatal(w.Code)
	}
}
func TestSSE(t *testing.T) {
	e := engine.New(engine.DefaultConfig(), "test")
	server := httptest.NewServer(Handler(e, ""))
	defer server.Close()
	ctx, cancel := context.WithTimeout(context.Background(), time.Second)
	defer cancel()
	r, _ := http.NewRequestWithContext(ctx, "GET", server.URL+"/api/events", nil)
	response, err := http.DefaultClient.Do(r)
	if err != nil {
		t.Fatal(err)
	}
	defer response.Body.Close()
	scanner := bufio.NewScanner(response.Body)
	for scanner.Scan() {
		line := scanner.Text()
		if strings.HasPrefix(line, "data: ") {
			if !json.Valid([]byte(strings.TrimPrefix(line, "data: "))) {
				t.Fatal(line)
			}
			return
		}
	}
	t.Fatal("no SSE state")
}
