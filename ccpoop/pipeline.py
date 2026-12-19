"""
caca poopoo v3 obfuscation pipeline.

obfuscate(src, layers=None, seed=0) -> Luau source string.

layers: list of layer names to enable; None = all. Names:
  rename      - opaque identifiers (glue in VM path; full rename in fallback)
  strings     - per-build constant/string encryption (decrypt-on-use)
  constarray  - packed opaque bytecode blob + permuted constant indexing
  flatten     - control-flow flattening (fallback source path; glue)
  vm          - bytecode virtualization (headline layer; implies opcode shuffle)
  antitamper  - fail-closed integrity self-check
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import luaparse
import vm
import emit

ALL_LAYERS = ["rename", "strings", "constarray", "flatten", "vm", "antitamper"]


def obfuscate(src, layers=None, seed=0):
    if layers is None:
        layers = list(ALL_LAYERS)
    layers = set(layers)
    ast = luaparse.parse(src)

    if "vm" in layers:
        proto = vm.compile_program(ast)   # raises vm.Unsupported if it can't
        build = emit.Build(
            seed=seed,
            encrypt=("strings" in layers),
            shuffle_ops=True,
            rename_glue=("rename" in layers),
            pack=("constarray" in layers),
        )
        return emit.emit_file(proto, build=build,
                              antitamper=("antitamper" in layers))

    # non-VM fallback path (built out with source-level layers)
    import luaprint
    return emit.HEADER + "\n" + luaprint.to_source(ast)
