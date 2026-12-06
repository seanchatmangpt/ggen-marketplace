# SPDX-License-Identifier: LicenseRef-P28-SIL-3.0-Universal
# Projected by ggen from ash-host-projection-pack (ontology.ttl). Do not hand-edit.
# Reference (provenance only): /Users/sac/fmam/otp/lib/fmam_otp/ash_host.ex.
# Skeleton law: every action refuses 0xE507 until a real body is authored (no stub returns ok).
# Quarantine law: domain authorizes always, unregistered resources are not allowed, and the
# resource authorizer is the fixed AshHost.PolicyAuthorizer.

defmodule AshHostProjection.Wasm.ComponentStream do
  @moduledoc """
  Projected skeleton for `AshHost.Wasm.ComponentStream`: B=1 single-writer component stream inspector.
  """

  use Ash.Resource,
    domain: AshHostProjection.Wasm,
    authorizers: [AshHost.PolicyAuthorizer]

  @action_ops %{
    inspect_channel: 0x0602,
  }

  resource do
    description "B=1 single-writer component stream inspector."
  end

  actions do
    action :inspect_channel, :map do
      description "Projected capability inspect_channel (0x0602)."

      run fn _input, _context ->
        {:error, {:refused, 0xE507, :projection_skeleton_not_implemented}}
      end
    end

  end

  @doc "Returns the closed FMAM opcode for `action`, or `:error`."
  @spec action_op(atom()) :: {:ok, non_neg_integer()} | :error
  def action_op(action) when is_atom(action), do: Map.fetch(@action_ops, action)
  def action_op(_other), do: :error

  @doc "Returns the closed action-to-opcode map."
  @spec action_ops() :: %{atom() => non_neg_integer()}
  def action_ops, do: @action_ops
end

defmodule AshHostProjection.Wasm.MemoryArena do
  @moduledoc """
  Projected skeleton for `AshHost.Wasm.MemoryArena`: FM-01 memory arena planner capped at 2048 pages.
  """

  use Ash.Resource,
    domain: AshHostProjection.Wasm,
    authorizers: [AshHost.PolicyAuthorizer]

  @action_ops %{
    plan_arena: 0x0303,
  }

  resource do
    description "FM-01 memory arena planner capped at 2048 pages."
  end

  actions do
    action :plan_arena, :map do
      description "Projected capability plan_arena (0x0303)."

      run fn _input, _context ->
        {:error, {:refused, 0xE507, :projection_skeleton_not_implemented}}
      end
    end

  end

  @doc "Returns the closed FMAM opcode for `action`, or `:error`."
  @spec action_op(atom()) :: {:ok, non_neg_integer()} | :error
  def action_op(action) when is_atom(action), do: Map.fetch(@action_ops, action)
  def action_op(_other), do: :error

  @doc "Returns the closed action-to-opcode map."
  @spec action_ops() :: %{atom() => non_neg_integer()}
  def action_ops, do: @action_ops
end

defmodule AshHostProjection.Wasm.WasmModule do
  @moduledoc """
  Projected skeleton for `AshHost.Wasm.WasmModule`: CAS wasm artifact inspector enforcing the guest JSPI ban.
  """

  use Ash.Resource,
    domain: AshHostProjection.Wasm,
    authorizers: [AshHost.PolicyAuthorizer]

  @action_ops %{
    inspect_module: 0x0504,
  }

  resource do
    description "CAS wasm artifact inspector enforcing the guest JSPI ban."
  end

  actions do
    action :inspect_module, :map do
      description "Projected capability inspect_module (0x0504)."

      run fn _input, _context ->
        {:error, {:refused, 0xE507, :projection_skeleton_not_implemented}}
      end
    end

  end

  @doc "Returns the closed FMAM opcode for `action`, or `:error`."
  @spec action_op(atom()) :: {:ok, non_neg_integer()} | :error
  def action_op(action) when is_atom(action), do: Map.fetch(@action_ops, action)
  def action_op(_other), do: :error

  @doc "Returns the closed action-to-opcode map."
  @spec action_ops() :: %{atom() => non_neg_integer()}
  def action_ops, do: @action_ops
end

defmodule AshHostProjection.Wasm do
  @moduledoc """
  Projected skeleton for `AshHost.Wasm`: CAS wasm module inspection, FM-01 memory arena planning, and B=1 component streams.
  """

  use Ash.Domain,
    validate_config_inclusion?: false,
    extensions: [AshHost.DomainExtension]

  domain do
    description "CAS wasm module inspection, FM-01 memory arena planning, and B=1 component streams."
  end

  authorization do
    authorize :always
  end

  resources do
    allow_unregistered? false

    resource AshHostProjection.Wasm.ComponentStream do
      define :inspect_channel
    end

    resource AshHostProjection.Wasm.MemoryArena do
      define :plan_arena
    end

    resource AshHostProjection.Wasm.WasmModule do
      define :inspect_module
    end
  end
end

