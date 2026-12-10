package httpapi

import (
	"crypto/subtle"
	"embed"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"io/fs"
	"net/http"
	"strings"
	"time"

	"example.com/digital-asset-simulator/internal/engine"
)

//go:embed web/*
var assets embed.FS

func write(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}
func fail(w http.ResponseWriter, status int, message string) {
	write(w, status, map[string]string{"error": message})
}
func decode(w http.ResponseWriter, r *http.Request, v any) bool {
	r.Body = http.MaxBytesReader(w, r.Body, 8192)
	d := json.NewDecoder(r.Body)
	d.DisallowUnknownFields()
	if err := d.Decode(v); err != nil {
		fail(w, 400, "invalid JSON: "+err.Error())
		return false
	}
	if err := d.Decode(new(any)); err != io.EOF {
		fail(w, 400, "expected one JSON object")
		return false
	}
	return true
}
func Handler(e *engine.Engine, token string) http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, r *http.Request) { write(w, 200, map[string]string{"status": "ok"}) })
	mux.HandleFunc("GET /api/state", func(w http.ResponseWriter, r *http.Request) { write(w, 200, e.State()) })
	mux.HandleFunc("POST /api/orders", func(w http.ResponseWriter, r *http.Request) {
		var request engine.Request
		if !decode(w, r, &request) {
			return
		}
		order, err := e.Submit(request)
		if err != nil {
			code := 400
			if errors.Is(err, engine.ErrConflict) {
				code = 409
			}
			fail(w, code, err.Error())
			return
		}
		write(w, 200, order)
	})
	mux.HandleFunc("POST /api/orders/{id}/cancel", func(w http.ResponseWriter, r *http.Request) {
		o, err := e.Cancel(r.PathValue("id"))
		if err != nil {
			fail(w, 404, err.Error())
			return
		}
		write(w, 200, o)
	})
	mux.HandleFunc("POST /api/risk/halt", func(w http.ResponseWriter, r *http.Request) {
		var body struct {
			Enabled *bool `json:"enabled"`
		}
		if !decode(w, r, &body) {
			return
		}
		if body.Enabled == nil {
			fail(w, 400, "enabled boolean is required")
			return
		}
		e.Halt(*body.Enabled)
		write(w, 200, map[string]bool{"halted": *body.Enabled})
	})
	mux.HandleFunc("GET /api/events", func(w http.ResponseWriter, r *http.Request) {
		flusher, ok := w.(http.Flusher)
		if !ok {
			fail(w, 500, "streaming unavailable")
			return
		}
		w.Header().Set("Content-Type", "text/event-stream")
		w.Header().Set("Cache-Control", "no-cache")
		w.Header().Set("X-Accel-Buffering", "no")
		ticker := time.NewTicker(500 * time.Millisecond)
		defer ticker.Stop()
		for {
			state := e.State()
			raw, _ := json.Marshal(state)
			_ = http.NewResponseController(w).SetWriteDeadline(time.Now().Add(5 * time.Second))
			if _, err := fmt.Fprintf(w, "id: %d\nevent: state\ndata: %s\n\n", state.Sequence, raw); err != nil {
				return
			}
			flusher.Flush()
			select {
			case <-r.Context().Done():
				return
			case <-ticker.C:
			}
		}
	})
	sub, _ := fs.Sub(assets, "web")
	mux.Handle("GET /", http.FileServer(http.FS(sub)))
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("X-Content-Type-Options", "nosniff")
		w.Header().Set("Referrer-Policy", "no-referrer")
		// Local demo API: browser mutations must originate from the same host.
		if strings.HasPrefix(r.URL.Path, "/api/") && r.Method != "GET" {
			origin := r.Header.Get("Origin")
			if origin != "" && origin != "http://"+r.Host && origin != "https://"+r.Host {
				fail(w, 403, "cross-origin mutations forbidden")
				return
			}
			if token != "" && subtle.ConstantTimeCompare([]byte(r.Header.Get("Authorization")), []byte("Bearer "+token)) != 1 {
				fail(w, 401, "bearer token required")
				return
			}
		}
		mux.ServeHTTP(w, r)
	})
}
