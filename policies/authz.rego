# Example OPA policy for authorization
# Place this file in policies/authz.rego when using OPA

package authz

import rego.v1

# Default deny
default allow := false

# Allow health check endpoints without authentication
allow if {
    input.request.path == "/healthz"
}

allow if {
    input.request.path == "/readyz"
}

allow if {
    input.request.path == "/metrics"
}

# Allow API requests with valid tenant context
allow if {
    # Ensure tenant_id is provided
    input.context.tenant_id != ""
    input.context.tenant_id != "default"
    
    # Path starts with /api/
    startswith(input.request.path, "/api/")
}

# Example: Allow all GET requests for development
# Remove this in production!
allow if {
    input.request.method == "GET"
}
