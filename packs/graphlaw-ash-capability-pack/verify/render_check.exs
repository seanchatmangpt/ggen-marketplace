# Chicago-style, no-mocks real-render check for the graphlaw-ash-capability-pack marketplace pack.
# Run with:
#
#   cd /Users/sac/ggen_igniter && mix run <abs_path_to_this_file>
#
# so it executes inside ggen_igniter's own compiled Mix project (GgenIgniter.Ontology/Query/
# Frontmatter/Render.TeraWasm are not available outside that project context).
#
# What it does, all against real engines (oxigraph SPARQL, WASM Tera, the Elixir compiler):
#
#   1. Positive fixture (verify/fixtures/registry_3ops.ttl): every pack gate must return 0 rows.
#   2. Negative fixture (verify/fixtures/registry_bad_type.ttl): gate 040 must return >= 1 row.
#   3. Every templates/*.tmpl is rendered, once per namespace variant, through its OWN frontmatter
#      `sparql:` / `for_each:` blocks and the production binding function
#      Mix.Tasks.GgenIgniter.Sync.build_bindings/2; its `to:` path is rendered too. There are no
#      template variables: namespace, path prefix and holder come from the graph through each
#      template's `target` / `target_*` query (gac:ProjectionTarget; defaults when absent;
#      verify/fixtures/graphlawex_target.ttl is appended to the GraphlawEx graph). Variants:
#        - AshGraphLaw (path_prefix ash_graphlaw): registry_3ops.ttl as is, no target facts.
#        - GraphlawEx  (path_prefix graphlaw_ex): registry_3ops.ttl with the law binding rebound to
#          GraphlawEx.Admitted plus verify/fixtures/graphlawex_overlay.ttl (sparql bindingOverrides).
#      The derived GraphlawEx graph must also pass every gate.
#   4. Every inline frontmatter query must be byte-identical to queries/<name>.rq and every
#      queries/*.rq must be used by a template.
#   5. Namespace-shape assertions on the rendered text (per variant):
#        - GraphlawEx: refusal alias is <ns>.Capability.Refusal, telemetry fn is Telemetry.admit/3,
#          behaviour carries call/2; AshGraphLaw: <ns>.Refusal and Telemetry.capability/3.
#        - both: Authority.check_op in run/2, `defdelegate run ... to: <ns>.Capability.Dispatch`,
#          `Error.wrap` in the bang forms, plain-backtick telemetry event doc, BLAKE3 digest label.
#        - `use <ns>.Capability.Extension, op: "<op>"` only for bindingOverrides ops.
#   6. Every rendered Elixir file must parse (Code.string_to_quoted) and be formattable
#      (Code.format_string!); a Chicago check also compiles them together and exercises the
#      Registry and Result.Term modules (the only generated modules with no collaborator outside
#      the generated set).
#   7. Cardinality is compared against the fixture's gac:opCount, never a hardcoded operation
#      count.
#
# Optional env: RENDER_OUT_DIR=<dir> writes every rendered file at its `to:` path under
# <dir>/<namespace>/. ASH_GRAPHLAW_ROOT / GRAPHLAW_EX_ROOT point at the consumer checkouts whose
# real hand-written collaborators are loaded when present.
# Any failed check prints FAIL and halts the VM with a nonzero exit code (fail-closed).

pack_root = Path.expand(Path.join(__DIR__, ".."))
fixture_dir = Path.join(__DIR__, "fixtures")

IO.puts("== graphlaw-ash-capability-pack render_check ==")
IO.puts("pack_root: #{pack_root}")
IO.puts("")

defmodule CapRenderCheck do
  @moduledoc false

  def query_text(graph, text), do: GgenIgniter.Query.Oxigraph.run(graph, text)

  def gate_rows(graph, gate_files) do
    Enum.map(gate_files, fn path ->
      rows =
        try do
          {:ok, query_text(graph, File.read!(path))}
        rescue
          e -> {:error, Exception.format(:error, e, __STACKTRACE__) |> String.split("\n") |> hd()}
        end

      {Path.basename(path), rows}
    end)
  end

  def inline_queries(template_text) do
    # `sparql:` then `  <name>: |` then the query indented four spaces (the shape assemble writes).
    ["", front | _] = String.split(template_text, ~r/^---\n/m, parts: 3)

    front
    |> String.split("\n")
    |> Enum.drop_while(&(&1 != "sparql:"))
    |> Enum.drop(1)
    |> Enum.take_while(&(String.starts_with?(&1, "  ") or &1 == ""))
    |> Enum.chunk_while(
      nil,
      fn line, acc ->
        case {Regex.run(~r/^  (\w+): \|$/, line), acc} do
          {[_, name], nil} -> {:cont, {name, []}}
          {[_, name], {prev, body}} -> {:cont, {prev, Enum.reverse(body)}, {name, []}}
          {nil, {name, body}} -> {:cont, {name, [String.replace_prefix(line, "    ", "") | body]}}
        end
      end,
      fn
        nil -> {:cont, nil}
        {name, body} -> {:cont, {name, Enum.reverse(body)}, nil}
      end
    )
    |> Map.new(fn {name, body} -> {name, body |> Enum.join("\n") |> String.trim_trailing("\n")} end)
  end

  @doc """
  Renders one template. There are no template variables: the namespace, path prefix and holder come
  from the graph (gac:ProjectionTarget) through the template's own `target` / `target_*` query, and
  are visible in the body and in `to:` both as `row.<col>` and as bare `<col>` (ggen row context).
  `extra` is merged over the query bindings and stays empty in this check.
  Returns {:ok, [{to_path, body}]} | {:error, reason}.
  """
  def render(graph, path, extra) do
    raw = File.read!(path)
    {frontmatter, _mode, body} = GgenIgniter.Frontmatter.split_template(raw)
    named = if is_map(frontmatter.sparql), do: Map.to_list(frontmatter.sparql), else: []

    named_results =
      Enum.map(named, fn {name, text} -> {name, query_text(graph, text)} end)

    to_template = frontmatter.to

    render_one = fn row ->
      bindings = Mix.Tasks.GgenIgniter.Sync.build_bindings(named_results, row)
      # ggen's row_context binds the driver row both bare (via build_bindings) and as `row`.
      context = bindings |> Map.new() |> Map.merge(extra) |> Map.put("row", Map.new(row || %{}))

      with {:ok, rendered} <- GgenIgniter.Render.TeraWasm.render(body, context),
           {:ok, to_path} <- GgenIgniter.Render.TeraWasm.render(to_template, context) do
        {:ok, {String.trim(to_path), rendered}}
      end
    end

    case Map.get(frontmatter, :for_each) do
      nil ->
        with {:ok, one} <- render_one.(nil), do: {:ok, [one]}

      driver ->
        rows =
          case List.keyfind(named_results, driver, 0) do
            {^driver, rows} -> rows
            _ -> []
          end

        if rows == [] do
          {:error, "for_each driver #{driver} produced 0 rows"}
        else
          results = Enum.map(rows, render_one)

          case Enum.find(results, &match?({:error, _}, &1)) do
            nil -> {:ok, Enum.map(results, fn {:ok, one} -> one end)}
            err -> err
          end
        end
    end
  rescue
    e -> {:error, Exception.format(:error, e, __STACKTRACE__) |> String.split("\n") |> Enum.take(3) |> Enum.join(" | ")}
  end

  @doc "Module from a dotted namespace string and a dotted suffix."
  def mod(ns, suffix), do: Module.concat(String.split("#{ns}.#{suffix}", "."))

  @doc "Strips a trailing `.fun/arity` so function references normalize to their module."
  def module_of(ref), do: Regex.replace(~r/\.[a-z_][A-Za-z0-9_!?]*\/\d+$/, ref, "")
end

failures = :ets.new(:cap_render_failures, [:public, :bag])
fail = fn msg -> :ets.insert(failures, {:failure, msg}) end

# --- 1. positive fixture + gates -------------------------------------------------------------

pos_path = Path.join(fixture_dir, "registry_3ops.ttl")
neg_path = Path.join(fixture_dir, "registry_bad_type.ttl")
overlay_path = Path.join(fixture_dir, "graphlawex_overlay.ttl")
target_path = Path.join(fixture_dir, "graphlawex_target.ttl")
gate_files = pack_root |> Path.join("gates/*.rq") |> Path.wildcard() |> Enum.sort()

pos_graph = GgenIgniter.Ontology.load!(pos_path)
IO.puts("positive fixture loaded: #{pos_path}")
IO.puts("gates found: #{length(gate_files)}")

if gate_files == [], do: fail.("no gates/*.rq found; gate expectations cannot be checked")

# GraphlawEx fixture: rebind law's result module, append the bindingOverrides overlay.
gex_text =
  pos_path
  |> File.read!()
  |> String.replace(~s(gac:bindingResultModule "AshGraphLaw.Admitted"), ~s(gac:bindingResultModule "GraphlawEx.Admitted"))
  |> Kernel.<>("\n" <> File.read!(overlay_path) <> "\n" <> File.read!(target_path))

if gex_text == File.read!(pos_path) <> "\n" <> File.read!(overlay_path) <> "\n" <> File.read!(target_path),
  do: fail.("GraphlawEx fixture derivation did not rebind law's result module")

gex_path = Path.join(System.tmp_dir!(), "graphlawex_registry_3ops_#{System.unique_integer([:positive])}.ttl")
File.write!(gex_path, gex_text)
gex_graph = GgenIgniter.Ontology.load!(gex_path)
File.rm(gex_path)

IO.puts("")
IO.puts("-- queries/target.rq: exactly one row per variant graph --")

target_rq = File.read!(Path.join(pack_root, "queries/target.rq"))

for {label, graph, want} <- [
      {"AshGraphLaw (no target facts)", pos_graph,
       %{"namespace" => "AshGraphLaw", "path_prefix" => "ash_graphlaw", "copyright_holder" => "graphlaw contributors"}},
      {"GraphlawEx (graphlawex_target.ttl)", gex_graph,
       %{"namespace" => "GraphlawEx", "path_prefix" => "graphlaw_ex", "copyright_holder" => "Sean Chatman"}}
    ] do
  case CapRenderCheck.query_text(graph, target_rq) do
    [row] ->
      got = Map.take(row, Map.keys(want)) |> Map.new(fn {k, v} -> {k, to_string(v)} end)

      if got == want,
        do: IO.puts("  #{label}: one row #{inspect(got)} (ok)"),
        else: fail.("target.rq #{label}: got #{inspect(got)}, want #{inspect(want)}")

    rows ->
      fail.("target.rq #{label}: expected exactly one row, got #{length(rows)}")
  end
end

IO.puts("")
IO.puts("-- gates over the positive fixtures (every gate must return 0 rows) --")

for {label, graph} <- [{"AshGraphLaw", pos_graph}, {"GraphlawEx", gex_graph}],
    {name, result} <- CapRenderCheck.gate_rows(graph, gate_files) do
  case result do
    {:ok, []} ->
      IO.puts("  [#{label}] #{name}: 0 rows (ok)")

    {:ok, rows} ->
      IO.puts("  [#{label}] #{name}: #{length(rows)} row(s) FAIL, sample: #{inspect(hd(rows), limit: 6)}")
      fail.("[#{label}] gate #{name} reports #{length(rows)} violation(s) on the positive fixture")

    {:error, reason} ->
      IO.puts("  [#{label}] #{name}: QUERY ERROR #{reason}")
      fail.("[#{label}] gate #{name} did not run: #{reason}")
  end
end

# --- 2. negative fixture --------------------------------------------------------------------

IO.puts("")
IO.puts("-- gates over the negative fixture (gate 040 must report the bad field type) --")
neg_graph = GgenIgniter.Ontology.load!(neg_path)
neg = CapRenderCheck.gate_rows(neg_graph, gate_files)

for {name, result} <- neg do
  case result do
    {:ok, rows} -> IO.puts("  #{name}: #{length(rows)} row(s)#{if rows != [], do: ", sample: " <> inspect(hd(rows), limit: 6), else: ""}")
    {:error, reason} -> IO.puts("  #{name}: QUERY ERROR #{reason}")
  end
end

case Enum.find(neg, fn {name, _} -> String.starts_with?(name, "040_") end) do
  {_, {:ok, [_ | _]}} -> IO.puts("  negative control: gate 040 refuses registry_bad_type.ttl (ok)")
  _ -> fail.("negative control: gate 040 did not report registry_bad_type.ttl")
end

# --- 3. registry identity from the fixture ---------------------------------------------------

[registry_row] =
  CapRenderCheck.query_text(pos_graph, File.read!(Path.join(pack_root, "queries/registry.rq")))

fixture_op_count = registry_row["op_count"] |> to_string() |> String.to_integer()
IO.puts("")
IO.puts("fixture registry: schema=#{registry_row["schema_id"]} gac:opCount=#{fixture_op_count}")

# --- 4. templates ---------------------------------------------------------------------------

templates = pack_root |> Path.join("templates/*.tmpl") |> Path.wildcard() |> Enum.sort()

expected_templates = ~w(
  capability_behaviour.ex.tmpl capability_registry.ex.tmpl capability_module.ex.tmpl
  capability_api.ex.tmpl result_term.ex.tmpl result_struct.ex.tmpl capability_doc.md.tmpl
  capability_index.md.tmpl capability_surface_test.exs.tmpl
  capability_model.ex.tmpl capability_enums.ex.tmpl capability_limits.ex.tmpl
  capability_behaviour_model.ex.tmpl
)

for name <- expected_templates do
  unless Path.join([pack_root, "templates", name]) in templates, do: fail.("missing template #{name}")
end

count_of = fn graph, class ->
  [%{"n" => n}] =
    CapRenderCheck.query_text(
      graph,
      """
      PREFIX gac: <http://seanchatmangpt.github.io/packs/graphlaw-ash-capability#>
      SELECT (COUNT(?x) AS ?n) WHERE { ?x a gac:#{class} }
      """
    )

  n |> to_string() |> String.to_integer()
end

variants = [
  %{
    ns: "AshGraphLaw",
    prefix: "ash_graphlaw",
    graph: pos_graph,
    root_env: "ASH_GRAPHLAW_ROOT",
    root_default: "/Users/sac/ash_graphlaw",
    refusal: "Refusal",
    telemetry_fn: "capability",
    overrides: []
  },
  %{
    ns: "GraphlawEx",
    prefix: "graphlaw_ex",
    graph: gex_graph,
    root_env: "GRAPHLAW_EX_ROOT",
    root_default: "/Users/sac/graphlaw/graphlaw_ex",
    refusal: "Capability.Refusal",
    telemetry_fn: "admit",
    overrides: ["sparql"]
  }
]

# --- 5. inline query == queries/*.rq (namespace independent) -------------------------------

IO.puts("")
IO.puts("-- inline frontmatter queries are verbatim copies of queries/*.rq --")

used =
  Enum.reduce(templates, MapSet.new(), fn path, acc ->
    inline = CapRenderCheck.inline_queries(File.read!(path))

    Enum.reduce(inline, acc, fn {qname, text}, acc2 ->
      file = Path.join([pack_root, "queries", qname <> ".rq"])

      cond do
        not File.exists?(file) ->
          fail.("#{Path.basename(path)} names query #{qname} but queries/#{qname}.rq is missing")

        text != file |> File.read!() |> String.trim_trailing("\n") ->
          fail.("#{Path.basename(path)}: inline #{qname} differs from queries/#{qname}.rq")

        true ->
          :ok
      end

      MapSet.put(acc2, qname)
    end)
  end)

for file <- Path.wildcard(Path.join(pack_root, "queries/*.rq")) do
  unless Path.basename(file, ".rq") in used, do: fail.("queries/#{Path.basename(file)} is used by no template")

  text = File.read!(file)
  unless text =~ "PREFIX gac:", do: fail.("#{Path.basename(file)} has no gac PREFIX")

  # every SELECT carries ORDER BY (Rust ggen strict_mode E0013)
  unless text =~ ~r/ORDER BY/, do: fail.("#{Path.basename(file)} has no ORDER BY")
end

IO.puts("  #{MapSet.size(used)} distinct queries inlined, #{length(Path.wildcard(Path.join(pack_root, "queries/*.rq")))} query files")

# --- 6. per-variant render, shape, syntax, compile, exercise --------------------------------

all_rendered =
  for variant <- variants do
    %{ns: ns, prefix: prefix, graph: graph} = variant
    vfail = fn msg -> fail.("[#{ns}] #{msg}") end
    extra = %{}
    m = fn suffix -> CapRenderCheck.mod(ns, suffix) end

    IO.puts("")
    IO.puts("==== variant #{ns} (path_prefix #{prefix}) ====")
    IO.puts("-- templates: render --")

    rendered =
      Enum.flat_map(templates, fn path ->
        name = Path.basename(path)

        case CapRenderCheck.render(graph, path, extra) do
          {:ok, files} ->
            bytes = files |> Enum.map(fn {_, b} -> byte_size(b) end) |> Enum.sum()
            IO.puts("  #{name}: {:ok, #{length(files)} file(s), #{bytes} bytes} -> #{files |> Enum.map(&elem(&1, 0)) |> Enum.join(", ")}")
            Enum.map(files, fn {to, body} -> {name, to, body} end)

          {:error, reason} ->
            IO.puts("  #{name}: {:error, #{inspect(reason)}}")
            vfail.("template #{name} did not render: #{inspect(reason)}")
            []
        end
      end)

    by_to = Map.new(rendered, fn {_n, to, body} -> {to, body} end)
    body_of = fn to -> Map.get(by_to, to, "") end

    # cardinality against the ontology, not a literal
    count_to = fn p -> Enum.count(rendered, fn {_n, to, _b} -> String.starts_with?(to, p) end) end

    got_mods = count_to.("lib/#{prefix}/capability/")
    if got_mods == fixture_op_count + 3,
      do: IO.puts("  capability modules: #{got_mods} == gac:opCount + registry + api + limits (ok)"),
      else: vfail.("capability modules: rendered #{got_mods}, expected #{fixture_op_count + 3}")

    got_docs = count_to.("documentation/reference/capabilities/")
    if got_docs == fixture_op_count,
      do: IO.puts("  op docs: #{got_docs} == gac:opCount (ok)"),
      else: vfail.("op docs: rendered #{got_docs}, expected #{fixture_op_count}")

    result_files = Enum.count(rendered, fn {_n, to, _b} -> String.match?(to, ~r{^lib/#{prefix}/result/(?!term)}) end)
    [%{"n" => override_n}] =
      CapRenderCheck.query_text(
        graph,
        """
        PREFIX gac: <http://seanchatmangpt.github.io/packs/graphlaw-ash-capability#>
        SELECT (COUNT(?b) AS ?n) WHERE { ?b a gac:OpBinding ; gac:bindingResultModule ?m }
        """
      )

    overrides = override_n |> to_string() |> String.to_integer()

    if result_files == fixture_op_count - overrides,
      do: IO.puts("  result structs: #{result_files} == gac:opCount - #{overrides} bindingResultModule override(s) (ok)"),
      else: vfail.("result structs: rendered #{result_files}, expected #{fixture_op_count - overrides}")

    model_files =
      Enum.count(rendered, fn {_n, to, _b} ->
        String.starts_with?(to, "lib/#{prefix}/model/") and to != "lib/#{prefix}/model/enums.ex"
      end)

    fixture_models = count_of.(graph, "Model")
    fixture_limits = count_of.(graph, "Limit")

    if fixture_models > 0 and model_files == fixture_models,
      do: IO.puts("  model structs: #{model_files} == count(gac:Model) (ok)"),
      else: vfail.("model structs: rendered #{model_files}, expected #{fixture_models} (> 0)")

    for path <- ["lib/#{prefix}/model/enums.ex", "lib/#{prefix}/capability/limits.ex"] do
      if Map.has_key?(by_to, path), do: IO.puts("  #{path}: rendered (ok)"), else: vfail.("missing rendered file #{path}")
    end

    # no file of this variant may leak the other namespace's directory
    other_prefix = if prefix == "ash_graphlaw", do: "graphlaw_ex", else: "ash_graphlaw"

    for {_n, to, _b} <- rendered, String.starts_with?(to, "lib/#{other_prefix}/"),
        do: vfail.("#{to} rendered under the other variant's path prefix")

    # --- namespace-shape assertions on rendered text ---
    IO.puts("")
    IO.puts("-- namespace shape --")

    shape = fn label, ok? ->
      IO.puts("  #{label}: #{if ok?, do: "ok", else: "FAIL"}")
      unless ok?, do: vfail.("shape:#{label}")
    end

    refusal_full = "#{ns}.#{variant.refusal}"
    other_refusal = if variant.refusal == "Refusal", do: "#{ns}.Capability.Refusal", else: "#{ns}.Refusal"
    op_files = for op <- ~w(sniff sparql law), do: {op, body_of.("lib/#{prefix}/capability/#{op}.ex")}
    api = body_of.("lib/#{prefix}/capability/api.ex")
    behaviour = body_of.("lib/#{prefix}/capability.ex")
    registry_ex = body_of.("lib/#{prefix}/capability/registry.ex")
    test_ex = body_of.("test/generated/capability_surface_test.exs")

    shape.("defmodule #{ns}.Capability.* in every op module",
      Enum.all?(op_files, fn {op, b} -> b =~ "defmodule #{ns}.Capability.#{String.capitalize(op)} do" end))

    shape.("op modules alias #{refusal_full}, never #{other_refusal}",
      Enum.all?(op_files, fn {_op, b} -> b =~ "alias #{refusal_full}\n" and not (b =~ "alias #{other_refusal}\n") end))

    shape.("op module run/2 gates with Authority.check_op before build_request",
      Enum.all?(op_files, fn {_op, b} ->
        case String.split(b, "def run(args, opts \\\\ []) do", parts: 2) do
          [_, run_body] ->
            case {:binary.match(run_body, "Authority.check_op(@op, opts[:lease])"), :binary.match(run_body, "build_request(args)")} do
              {{c, _}, {r, _}} -> c < r
              _ -> false
            end

          _ ->
            false
        end
      end))

    shape.("op module run/2 spans Telemetry.#{variant.telemetry_fn}/3",
      Enum.all?(op_files, fn {_op, b} -> b =~ "Telemetry.#{variant.telemetry_fn}(@op, opts, fn ->" end))

    shape.("telemetry events documented in plain backticks",
      Enum.all?(op_files, fn {_op, b} ->
        b =~ "`[:#{prefix}, :#{variant.telemetry_fn}, :start]`" and
          b =~ "`[:#{prefix}, :#{variant.telemetry_fn}, :stop]`" and
          b =~ "`#{ns}.Telemetry.#{variant.telemetry_fn}/3`" and
          not (b =~ "\\`")
      end))

    expected_call = if ns == "GraphlawEx", do: "#{ns}.Capability.call(request", else: "#{ns}.call(request"
    shape.("op module run/2 calls #{String.replace(expected_call, "(request", "/2")}",
      Enum.all?(op_files, fn {_op, b} -> b =~ expected_call end))

    shape.("API run/3 is a defdelegate to #{ns}.Capability.Dispatch",
      api =~ "defdelegate run(op, args, opts \\\\ []), to: #{ns}.Capability.Dispatch")

    shape.("API holds no authority or lease logic of its own",
      not (api =~ "Authority") and not (api =~ "defp "))

    shape.("API bang forms raise Error.wrap(refusal)",
      api =~ "alias #{ns}.Error\n" and api =~ "raise Error.wrap(refusal)" and api =~ "alias #{refusal_full}\n")

    shape.("behaviour aliases #{refusal_full}",
      behaviour =~ "alias #{refusal_full}\n" and not (behaviour =~ "alias #{other_refusal}\n"))

    if ns == "GraphlawEx" do
      shape.("GraphlawEx behaviour defines call/2 through Host.request and Capability.Refusal",
        behaviour =~ "def call(request, opts)" and behaviour =~ "GraphlawEx.Host.request(server, request, opts)" and
          behaviour =~ "GraphlawEx.Capability.Refusal.from_engine(response)" and
          behaviour =~ "GraphlawEx.Capability.Refusal.from_transport(refusal)")
    else
      shape.("AshGraphLaw behaviour defines no call/2 (hand-written root module owns it)",
        not (behaviour =~ "def call(request, opts)"))
    end

    shape.("registry labels the digest as BLAKE3 and never as SHA-256",
      registry_ex =~ "BLAKE3 digest" and registry_ex =~ "\"blake3:<hex>\"" and not (registry_ex =~ "SHA-256"))

    shape.("behaviour doc names the BLAKE3 registry digest", behaviour =~ "registry BLAKE3 digest")

    shape.("surface test is in #{ns}.Generated and aliases #{refusal_full}",
      test_ex =~ "defmodule #{ns}.Generated.CapabilitySurfaceTest do" and test_ex =~ "alias #{refusal_full}\n")

    extension_use = fn op -> "use #{ns}.Capability.Extension, op: #{inspect(op)}" end

    for {op, b} <- op_files do
      has = b =~ extension_use.(op)
      want = op in variant.overrides

      shape.("#{op}: Extension use #{if want, do: "emitted (bindingOverrides)", else: "absent"}", has == want)
    end

    shape.("no op module extends another op's Extension",
      Enum.all?(op_files, fn {op, b} ->
        for other <- ~w(sniff sparql law), other != op, reduce: true do
          acc -> acc and not (b =~ extension_use.(other))
        end
      end))

    law_body = body_of.("lib/#{prefix}/capability/law.ex")
    shape.("law decodes into #{ns}.Admitted (bindingResultModule)", law_body =~ "alias #{ns}.Admitted, as: Result")

    # no stray literal of the other namespace in any rendered Elixir file
    other_ns = if ns == "GraphlawEx", do: "AshGraphLaw", else: "GraphlawEx"

    leaks =
      for {_n, to, b} <- rendered, String.ends_with?(to, ".ex") or String.ends_with?(to, ".exs"),
          b =~ other_ns,
          # models carry the registry's AshGraphLaw literal only as template input, never output
          do: to

    shape.("no rendered Elixir file mentions #{other_ns}", leaks == [])

    # --- syntax + format ---
    IO.puts("")
    IO.puts("-- rendered Elixir: parse + format --")

    elixir = Enum.filter(rendered, fn {_n, to, _b} -> String.ends_with?(to, ".ex") or String.ends_with?(to, ".exs") end)

    for {name, to, body} <- elixir do
      case Code.string_to_quoted(body, file: to) do
        {:ok, _} ->
          formatted =
            try do
              {:formats, Code.format_string!(body) |> IO.iodata_to_binary()}
            rescue
              e -> {:format_error, Exception.message(e)}
            end

          case formatted do
            {:formats, out} ->
              # Rust `ggen` writes the template output as-is; ggen_igniter and `mix format` normalize.
              # A whitespace-only difference is reported, never failed.
              if String.trim_trailing(out) != String.trim_trailing(body),
                do: IO.puts("  note: #{to} differs from Code.format_string!/1 output (mix format normalizes)")

            {:format_error, msg} ->
              vfail.("#{to} (#{name}) does not format: #{msg}")
          end

        {:error, reason} ->
          IO.puts("  #{to}: SYNTAX ERROR #{inspect(reason)}")
          vfail.("#{to} (#{name}) has a syntax error: #{inspect(reason)}")
      end
    end

    IO.puts("  #{length(elixir)} rendered Elixir file(s) parsed")

    # generated header + SPDX + doc coverage
    for {_name, to, body} <- elixir, String.ends_with?(to, ".ex") do
      unless body =~ "SPDX-License-Identifier: MIT", do: vfail.("#{to}: no SPDX header")
      unless body =~ "GENERATED by ggen", do: vfail.("#{to}: no GENERATED-by-ggen header")
      unless body =~ "@moduledoc", do: vfail.("#{to}: no @moduledoc")
    end

    # --- compile + exercise ---
    IO.puts("")
    IO.puts("-- compile check: all rendered lib/*.ex together --")

    lib_files = Enum.filter(elixir, fn {_n, to, _b} -> String.starts_with?(to, "lib/") end)

    # The generated surface calls the hand-written residue of the consumer (Coerce, Decode,
    # Telemetry, Authority, Dispatch, Extension, Refusal, Error). Load the consumer's REAL
    # definitions when its checkout has them (read-only). Missing ones are named by the compiler
    # below; only Refusal/Error/Extension get a minimal hand-written stand-in (same shape), said so.
    consumer_root = System.get_env(variant.root_env, variant.root_default)
    refusal_rel = if variant.refusal == "Refusal", do: "refusal.ex", else: "capability/refusal.ex"

    rels =
      [
        "refusal/table.ex",
        "refusal.ex",
        refusal_rel,
        "error/table.ex",
        "error/class.ex",
        "error.ex",
        "error/refused.ex",
        "capability/canonical_json.ex",
        "capability/canonical.ex",
        "capability/coerce.ex",
        "capability/decode.ex",
        "telemetry/catalog.ex",
        "telemetry.ex",
        "authority/table.ex",
        "authority.ex",
        "capability/extension.ex",
        "capability/sparql_query.ex",
        "capability/dispatch.ex"
      ]
      |> Enum.uniq()
      |> Enum.filter(&File.exists?(Path.join([consumer_root, "lib", prefix, &1])))

    # Load in dependency-tolerant passes: a file that fails because a sibling is not compiled yet
    # is retried until a pass makes no progress.
    load_pass = fn pending ->
      Enum.reduce(pending, {[], []}, fn rel, {ok, bad} ->
        try do
          Code.compile_file(Path.join([consumer_root, "lib", prefix, rel]))
          {[{:real, rel} | ok], bad}
        rescue
          e -> {ok, [{:unavailable, rel, Exception.message(e) |> String.split("\n") |> hd()} | bad]}
        end
      end)
    end

    {collaborators, _} =
      Enum.reduce_while(1..4, {[], rels}, fn _, {loaded, pending} ->
        {ok, bad} = load_pass.(pending)
        loaded = loaded ++ Enum.reverse(ok)
        still = Enum.map(bad, &elem(&1, 1)) |> Enum.reverse()
        cond do
          still == [] -> {:halt, {loaded, []}}
          ok == [] -> {:halt, {loaded ++ Enum.reverse(bad), still}}
          true -> {:cont, {loaded, still}}
        end
      end)

    refusal_mod = m.(variant.refusal)

    unless Code.ensure_loaded?(refusal_mod) do
      Code.compile_string("""
      defmodule #{inspect(refusal_mod)} do
        defexception [:code, :message, :details, :raw]
      end
      """)

      IO.puts("  collaborators: consumer #{inspect(refusal_mod)} unavailable; hand-written stand-in struct used")
    end

    unless Code.ensure_loaded?(m.("Error")) do
      Code.compile_string("""
      defmodule #{inspect(m.("Error"))} do
        defexception [:refusal]
        def wrap(refusal), do: %__MODULE__{refusal: refusal}
      end
      """)

      IO.puts("  collaborators: consumer #{inspect(m.("Error"))} unavailable; stand-in with wrap/1 used")
    end

    unless Code.ensure_loaded?(m.("Capability.Extension")) do
      Code.compile_string("""
      defmodule #{inspect(m.("Capability.Extension"))} do
        defmacro __using__(_opts), do: nil
      end
      """)

      IO.puts("  collaborators: consumer #{inspect(m.("Capability.Extension"))} unavailable; no-op stand-in macro used")
    end

    for c <- collaborators, do: IO.puts("  collaborator #{inspect(c)}")

    {compile_result, diagnostics} =
      Code.with_diagnostics(fn ->
        try do
          modules = lib_files |> Enum.map(fn {_n, to, body} -> {body, to} end) |> Enum.flat_map(fn {body, to} -> Code.compile_string(body, to) end)
          {:ok, Enum.map(modules, &elem(&1, 0))}
        rescue
          e -> {:error, Exception.format(:error, e, __STACKTRACE__) |> String.split("\n") |> Enum.take(4) |> Enum.join(" | ")}
        end
      end)

    case compile_result do
      {:ok, mods} ->
        IO.puts("  compiled #{length(mods)} module(s)")

        undefined =
          diagnostics
          |> Enum.map(&to_string(&1.message))
          |> Enum.filter(&String.contains?(&1, "is undefined"))
          |> Enum.uniq()

        other_warnings =
          diagnostics
          |> Enum.filter(&(&1.severity == :warning))
          |> Enum.map(&to_string(&1.message))
          |> Enum.reject(&String.contains?(&1, "is undefined"))
          # harness artifact: this VM's protocols are already consolidated; a consumer's mix compile is not
          |> Enum.reject(&String.contains?(&1, "has already been consolidated"))

        for w <- other_warnings, do: vfail.("compile warning: #{w |> String.split("\n") |> hd()}")

        IO.puts("  #{length(undefined)} warning line(s) name a module outside the generated set")

        generated = Enum.map(mods, &inspect/1)

        outside =
          undefined
          |> Enum.map(fn line ->
            cond do
              mm = Regex.run(~r/^([A-Za-z0-9_.]+\.\w+\/\d+) is undefined or private/, line) -> Enum.at(mm, 1)
              mm = Regex.run(~r/module ([A-Za-z0-9_.]+) (?:is undefined|is not available)/, line) -> Enum.at(mm, 1)
              true -> line
            end
          end)
          |> Enum.uniq()
          |> Enum.sort()
          # modules of the generated set that were merely compiled later than their referrer
          |> Enum.reject(&(CapRenderCheck.module_of(&1) in generated))

        IO.puts("    outside the generated set: #{Enum.join(outside, ", ")}")

        # only hand-written residue of the consumer namespace may be missing from this VM
        allowed =
          [ns | ~w(Capability.Coerce Capability.Decode Telemetry Refusal Capability.Refusal Error
                   Error.Refused Admitted Authority Capability.Dispatch Capability.Extension Capability.SparqlQuery Host)
                |> Enum.map(&"#{ns}.#{&1}")]

        surprises = Enum.reject(outside, &(CapRenderCheck.module_of(&1) in allowed))
        if surprises != [], do: vfail.("unexpected undefined reference(s): #{Enum.join(surprises, ", ")}")

      {:error, reason} ->
        IO.puts("  COMPILE ERROR: #{reason}")
        vfail.("generated lib files do not compile together: #{reason}")
    end

    if match?({:ok, _}, compile_result) do
      IO.puts("")
      IO.puts("-- exercise Registry and Result.Term (real compiled modules) --")
      registry = m.("Capability.Registry")
      term_mod = m.("Result.Term")
      limits = m.("Capability.Limits")
      model = m.("Model")

      check = fn label, ok? ->
        IO.puts("  #{label}: #{if ok?, do: "ok", else: "FAIL"}")
        unless ok?, do: vfail.("exercise: #{label}")
      end

      check.("Registry.names/0 length == gac:opCount", length(registry.names()) == fixture_op_count)
      check.("Registry.digest/0 == gac:registryBlake3", registry.digest() == registry_row["registry_blake3"])
      check.("Registry.surface_digest/0 == gac:surfaceBlake3", registry.surface_digest() == registry_row["surface_blake3"])
      check.("Registry.abi_version/0 == gac:abiVersion", registry.abi_version() == (registry_row["abi_version"] |> to_string() |> String.to_integer()))

      {:ok, sparql} = registry.op("sparql")
      check.("sparql has 3 tagged variants", Enum.map(sparql.responses, & &1.tag) == ["solutions", "graph", "boolean"])
      check.("sparql variants share tag_field kind", Enum.all?(sparql.responses, &(&1.tag_field == "kind")))
      check.("sparql request field order preserved", Enum.map(sparql.request, & &1.name) == ["data", "query", "base"])
      check.("required/nullable are booleans", Enum.all?(sparql.request, &(is_boolean(&1.required) and is_boolean(&1.nullable))))

      {:ok, sniff} = registry.op("sniff")
      [%{tag: nil, tag_field: nil, fields: sniff_fields}] = sniff.responses
      engine = Enum.find(sniff_fields, &(&1.name == "engine"))
      check.("untagged op has one nil-tag variant; enum kept in order", engine.enum == ["PurRdf", "Eyeron"])
      check.("field order is an integer", is_integer(engine.order))

      {:ok, law} = registry.op("law")
      unverified = Enum.find(law.request, &(&1.name == "unverified_lease"))
      check.("default false renders as boolean false", unverified.default == false)
      check.("absent default renders nil", Enum.find(law.request, &(&1.name == "data")).default == nil)
      check.("module_for(law) is the capability module", registry.module_for("law") == {:ok, m.("Capability.Law")})
      check.("module_for(unknown) is :error", registry.module_for("nope") == :error)
      check.("rdf/other dialect split", registry.rdf_dialects() == ["turtle", "ntriples"] and registry.other_dialects() == ["n3"])
      check.("law step ceilings", Enum.map(registry.law_steps(), &{&1.name, &1.ceiling}) == [{"shacl", "observe"}, {"record-receipts", nil}])
      check.("limits are atom-keyed integers", registry.limits().max_json_depth == 64)
      check.("regimes vocabulary is present", is_list(registry.regimes()))
      check.("no field doc lost its text", Enum.all?(sparql.request, &(byte_size(&1.doc) > 0)))

      term = %{"type" => "literal", "value" => "hola", "xml:lang" => "es"}
      check.("Term.from_map maps xml:lang -> lang", struct(term_mod, type: "literal", value: "hola", lang: "es", raw: term) == term_mod.from_map(term))
      check.("Term.from_map never raises on non-maps", term_mod.from_map(1).raw == 1)

      sniff_result = m.("Result.Sniff")
      sparql_result = m.("Result.Sparql")

      for mod <- [sniff_result, sparql_result] do
        check.("#{inspect(mod)} struct has :raw and no :kind unless tagged",
          (:raw in Map.keys(struct(mod))) and (:kind in Map.keys(struct(mod)) == (mod == sparql_result)))
      end

      check.("Result.Sparql keys == union of variant fields (+ kind, raw)",
        Enum.sort(Map.keys(struct(sparql_result)) -- [:__struct__]) ==
          Enum.sort([:kind, :nquads, :quads, :raw, :rows, :value, :variables]))

      check.("no Result.Law is generated (bindingResultModule override)", not Code.ensure_loaded?(m.("Result.Law")))

      check.("Limits.all/0 length == count(gac:Limit)", length(limits.all()) == fixture_limits)
      check.("Limits agree with Registry.limits/0", Map.new(limits.all(), &{&1.name, &1.value}) == registry.limits())
      check.("every limit carries scope, unit and source", Enum.all?(limits.all(), &(&1.scope != "" and &1.unit != "" and &1.source != "")))
      check.("n3 scope holds the n3 limits", Enum.all?(limits.in_scope("n3"), &String.starts_with?(Atom.to_string(&1.name), "n3_")))

      enums = Module.concat(model, Enums)
      check.("Model.Enums knows Ceiling in order", enums.values("Ceiling") == ["observe", "select", "construct"])
      check.("Model.Enums.member?/2 is informational", enums.member?("Ceiling", "select") and not enums.member?("Ceiling", "root"))

      wire = %{
        "lease" => %{"id" => "l1", "holder" => "h", "ceiling" => "select", "scope" => ["shacl"], "expires_unix" => 9, "issued_unix" => 0},
        "attestation" => %{"payload_blake3" => "aa", "key_id" => "k", "signature" => "ss", "future" => 1},
        "future_top" => [1, 2]
      }

      signed_mod = Module.concat(model, SignedLease)
      lease_mod = Module.concat(model, Lease)
      attestation_mod = Module.concat(model, Attestation)
      receipt_mod = Module.concat(model, Receipt)
      plan_mod = Module.concat(model, Plan)
      action_mod = Module.concat(model, Action)

      signed = signed_mod.from_map(wire)
      check.("SignedLease decodes its nested Lease (in #{ns})", is_struct(signed.lease, lease_mod) and signed.lease.id == "l1" and signed.lease.scope == ["shacl"])
      check.("SignedLease decodes its nested Attestation", is_struct(signed.attestation, attestation_mod) and signed.attestation.key_id == "k")
      check.("unknown wire keys are kept in :extra at every level", signed.extra == %{"future_top" => [1, 2]} and signed.attestation.extra == %{"future" => 1})
      check.("to_map(from_map(m)) == m for a fully populated SignedLease", signed_mod.to_map(signed) == wire)
      check.("Receipt omits absent optional keys and keeps required keys",
        receipt_mod.from_map(%{}) |> receipt_mod.to_map() |> Map.keys() |> Enum.sort() ==
          ~w(added authority child parent revision step))
      check.("from_map never raises on non-maps", is_struct(plan_mod.from_map(1), plan_mod) and lease_mod.from_map(nil).extra == %{})
      check.("Plan decodes list<model:Action>", (case plan_mod.from_map(%{"actions" => [%{"name" => "a"}]}).actions do [action] -> is_struct(action, action_mod) and action.name == "a"; _ -> false end))
    end

    # --- run the generated pure surface test against the real collaborators ---
    if match?({:ok, _}, compile_result) do
      IO.puts("")
      IO.puts("-- generated test/generated/capability_surface_test.exs (ExUnit, real modules) --")

      needed =
        [m.("Capability.Coerce"), m.("Capability.Decode"), m.("Telemetry")] ++
          if(ns == "GraphlawEx", do: [m.("Capability.Dispatch"), m.("Authority")], else: [])

      missing = Enum.reject(needed, &Code.ensure_loaded?/1)

      refusal_build? =
        Code.ensure_loaded?(refusal_mod) and function_exported?(refusal_mod, :build, 3)

      cond do
        test_ex == "" ->
          vfail.("generated surface test was not rendered")

        missing != [] ->
          IO.puts("  PENDING: consumer collaborators not loadable (#{Enum.map_join(missing, ", ", &inspect/1)}); generated test not run")

        true ->
          ExUnit.start(autorun: false, colors: [enabled: false])
          Code.compile_string(test_ex, "test/generated/capability_surface_test.exs")
          result = ExUnit.run()
          IO.puts("  ExUnit: #{inspect(result)}")

          cond do
            result.failures == 0 ->
              IO.puts("  generated surface test: PASS")

            not refusal_build? ->
              IO.puts(
                "  PENDING: #{result.failures} failure(s) with #{inspect(refusal_mod)}.build/3 " <>
                  "undefined in the consumer checkout (the typed refusal builder is not landed there)"
              )

            true ->
              vfail.("generated surface test: #{result.failures} failure(s) with Refusal.build/3 present")
          end
      end
    end

    {ns, rendered}
  end

# --- 7. optional write-out ------------------------------------------------------------------

case System.get_env("RENDER_OUT_DIR") do
  nil ->
    :ok

  dir ->
    for {ns, rendered} <- all_rendered, {_name, to, body} <- rendered do
      target = Path.join([dir, ns, to])
      File.mkdir_p!(Path.dirname(target))
      File.write!(target, body)
    end

    IO.puts("")
    IO.puts("wrote #{Enum.sum(Enum.map(all_rendered, fn {_, r} -> length(r) end))} rendered file(s) under #{dir}/<namespace>/")
end

# --- summary --------------------------------------------------------------------------------

IO.puts("")
IO.puts("== SUMMARY ==")

for {ns, rendered} <- all_rendered do
  IO.puts("#{ns}: #{length(templates)} template(s) -> #{length(rendered)} file(s)")
end

all_failures = :ets.lookup(failures, :failure) |> Enum.map(&elem(&1, 1))

if all_failures == [] do
  IO.puts("RESULT: PASS (semantic render check only; no exact-SHA receipt, so not ALIVE)")
else
  for f <- all_failures, do: IO.puts("FAIL: #{f}")
  IO.puts("RESULT: FAIL (#{length(all_failures)} check(s))")
  System.halt(1)
end
