/* Hosted reference for the AILIG validator schema bank. */
static const char *const validation_text[]={
    "kind name", /* PRIMITIVE */
    "profile read_only schema type type_sha256", /* DESCRIPTOR */
    "abi effects kind parameters result", /* SIGNATURE */
    "name type_sha256", /* PORT */
    "functions module module_sha256 profile read_only schema types", /* INTERFACE */
    "export name type_sha256", /* FUNCTION */
    "name source type_sha256", /* NAMED_REF */
    "source type_sha256", /* REF */
    "callee effects id inputs op outputs", /* CALL */
    "effects id inputs op outputs", /* OPERATION */
    "literal name type_sha256", /* LITERAL */
    "kind value", /* RETURN */
    "arguments kind target", /* JUMP */
    "condition false_arguments false_target kind true_arguments true_target", /* BRANCH */
    "blocks body_sha256 entry_block function interface read_only schema", /* BODY */
    "name operations parameters terminator", /* BLOCK */
    "bodies entrypoints interface linked_sha256 read_only schema", /* LINKED */
    "ailig.language-type-descriptor/0.3", /* TYPE_SCHEMA */
    "ailig.typed-module-interface/0.3", /* INTERFACE_SCHEMA */
    "ailig.structured-function-body/0.3", /* BODY_SCHEMA */
    "ailig.structured-linked-module/0.3", /* LINKED_SCHEMA */
    "ailig.structured-memory-module/0.4", /* MEMORY_SCHEMA */
    "pure", /* PURE */
    "freestanding", /* FREESTANDING */
    "value", /* VALUE */
    "left", /* LEFT */
    "right", /* RIGHT */
    "literal", /* LITERAL_NAME */
    "param", /* PARAM */
    "bool", /* BOOL */
    "u32", /* U32 */
    "u64", /* U64 */
};
