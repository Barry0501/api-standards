// Command print-routes prints the routes this service serves, for the api-standards route coverage check
// (service.routes_command in the api-standards config). Recipe for chi v5.
//
// Copy to api-standards/print-routes/main.go and change buildRouter and sample only: build your router the way your main does, with
// zero-value deps. Building the router never calls a handler, so nil handlers and repositories are safe. Turn on
// every optional group (feature flags) so no route is missed.
//
//	routes_command: go run ./api-standards/print-routes
package main

import (
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"reflect"
	"runtime"
	"sort"
	"strings"

	"github.com/go-chi/chi/v5"
)

// sample is true while buildRouter holds the demo routes below. Set it to false when it registers your own.
const sample = true

// buildRouter: CHANGE ME. Return your own router, e.g. api.NewRouter(api.Deps{}).
func buildRouter() chi.Router {
	r := chi.NewRouter()
	r.Route("/v1", func(r chi.Router) {
		r.Get("/orders", ok)
		r.Get("/orders/{order_id}", ok)
	})
	return r
}

func ok(w http.ResponseWriter, _ *http.Request) { w.WriteHeader(http.StatusOK) } // demo; delete with the demo routes

type route struct {
	Method   string `json:"method"`
	Path     string `json:"path"`
	Location string `json:"location"`
}

func main() {
	if sample {
		fmt.Fprintln(os.Stderr, "print-routes: buildRouter still holds the sample routes: register your own, then set sample to false")
		os.Exit(1)
	}
	out := []route{}
	err := chi.Walk(buildRouter(), func(method, path string, h http.Handler, _ ...func(http.Handler) http.Handler) error {
		path = strings.ReplaceAll(path, "/*/", "/") // chi.Walk joins mounted sub-routers with "/*"
		if len(path) > 1 {
			path = strings.TrimSuffix(path, "/")
		}
		out = append(out, route{method, path, handlerName(h)})
		return nil
	})
	if err != nil {
		os.Exit(1)
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].Path != out[j].Path {
			return out[i].Path < out[j].Path
		}
		return out[i].Method < out[j].Method
	})
	if err := json.NewEncoder(os.Stdout).Encode(out); err != nil {
		os.Exit(1)
	}
}

func handlerName(h http.Handler) string {
	if f, ok := h.(http.HandlerFunc); ok {
		name := runtime.FuncForPC(reflect.ValueOf(f).Pointer()).Name()
		if i := strings.LastIndex(name, "/"); i >= 0 {
			name = name[i+1:]
		}
		return strings.TrimSuffix(name, "-fm")
	}
	return reflect.TypeOf(h).String()
}
