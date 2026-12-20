// Command print-routes prints the routes this service serves, for the api-standards route coverage check
// (service.routes_command in the api-standards config). Recipe for Gin.
//
// Copy to api-standards/print-routes/main.go and change buildRouter and sample only: register your routes the way your main does,
// with zero-value deps. Registration never calls a handler, so nil handlers and repositories are safe. Turn on
// every optional group (feature flags) so no route is missed.
//
//	routes_command: go run ./api-standards/print-routes
package main

import (
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"sort"
	"strings"

	"github.com/gin-gonic/gin"
)

// sample is true while buildRouter holds the demo routes below. Set it to false when it registers your own.
const sample = true

// buildRouter: CHANGE ME. Call your own route setup here, e.g. routes.Register(r, routes.Deps{}).
func buildRouter() *gin.Engine {
	r := gin.New()
	v1 := r.Group("/v1")
	v1.GET("/orders", ok)
	v1.GET("/orders/:order_id", ok)
	return r
}

func ok(c *gin.Context) { c.Status(http.StatusOK) } // demo handler; delete with the demo routes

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
	gin.SetMode(gin.ReleaseMode) // no debug lines on stdout
	out := []route{}
	for _, r := range buildRouter().Routes() {
		out = append(out, route{r.Method, r.Path, shortName(r.Handler)})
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

func shortName(name string) string {
	if i := strings.LastIndex(name, "/"); i >= 0 {
		name = name[i+1:]
	}
	return strings.TrimSuffix(name, "-fm")
}
