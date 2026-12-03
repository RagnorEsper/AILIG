# Effect Root Separation 0.1

`read_namespace_separated(store_root, authorization_root, consumption)` trata o content
store e o journal como zonas distintas. O recibo deve existir apenas na raiz de
autorizacao; bindings sao lidos apenas da raiz do store. Trocar as raizes falha sem
fallback ou busca global. O wrapper colocalizado permanece somente para testes legados.
