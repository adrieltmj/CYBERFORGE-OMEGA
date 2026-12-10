# Industrial foundation 0.91.6 — built-in scientific extension contracts

Base: c7cada8135af5eec03489ce48f5aff675410e4e0.

Single source of truth for reviewed scientific operation name, owner, function and fixed admission credit. Signatures are derived once from the callable. Existing public immutable OPERATIONS, SIGNATURES and omega_resources.CREDITS interfaces remain available. The registry rejects duplicate names before mapping construction, malformed names, invalid credits, non-function objects, asynchronous/generator functions and unsupported parameter kinds. No engines are invoked by registry assembly.

Static migration compared all 47 old operation entries against 47 old credit entries, preserving names, functions, module ownership and credit values. Example catalogue and architecture gate remain separate for independent example validation; new operations require reviewed source changes, matching examples and regression tests. No dynamic registration, third-party plugin loading, arbitrary imports, user-defined execution, or external connectivity added. No new scientific operations in this increment.

Five regression tests authored for immutable maps, binding, duplicate detection, invalid metadata, unsupported signatures and existing catalogue compatibility. Actual imported callable signatures and integration compatibility are not yet validated at runtime. Compilation, tests and CI deferred per user instruction. Existing report schema and native package versions unchanged. Next: local scientific observability.
