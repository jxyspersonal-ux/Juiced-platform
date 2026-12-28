package com.juiced.payments.hardware

/**
 * Operator-supplied evidence required before even an open/close-only UART access check.
 *
 * The approval reference is recorded for traceability; this class cannot independently
 * authenticate a supplier approval. The operator must verify it against the supplier.
 */
data class Ts58ProbeAuthorization(
    val supplierApprovalReference: String,
    val supplierServiceStoppedConfirmed: Boolean,
    val approvedPortPath: String
) {
    fun validate(requestedPortPath: String) {
        require(supplierApprovalReference.trim().length >= 4) {
            "A supplier approval reference is required"
        }
        require(supplierServiceStoppedConfirmed) {
            "Supplier service must be confirmed stopped before checking UART access"
        }
        require(approvedPortPath in CANDIDATE_PORTS) {
            "Supplier approval must identify one documented candidate port"
        }
        require(requestedPortPath == approvedPortPath) {
            "Only the single supplier-approved candidate port may be checked"
        }
    }

    companion object {
        val CANDIDATE_PORTS = setOf("/dev/ttyS7", "/dev/ttyS1")
    }
}
