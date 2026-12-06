# SPDX-License-Identifier: LicenseRef-P28-SIL-3.0-Universal
# Projected by ggen from ash-host-projection-pack (ontology.ttl). Do not hand-edit.
# Reference (provenance only): /Users/sac/fmam/otp/lib/fmam_otp/ash_host.ex.
# Skeleton law: every action refuses 0xE507 until a real body is authored (no stub returns ok).
# Quarantine law: domain authorizes always, unregistered resources are not allowed, and the
# resource authorizer is the fixed AshHost.PolicyAuthorizer.

defmodule AshHostProjection.Neural.CompiledGraph do
  @moduledoc """
  Projected skeleton for `AshHost.Neural.CompiledGraph`: Bounded compiled graph inspector.
  """

  use Ash.Resource,
    domain: AshHostProjection.Neural,
    authorizers: [AshHost.PolicyAuthorizer]

  @action_ops %{
    inspect_graph: 0x0504,
  }

  resource do
    description "Bounded compiled graph inspector."
  end

  actions do
    action :inspect_graph, :map do
      description "Projected capability inspect_graph (0x0504)."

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

defmodule AshHostProjection.Neural.MlContext do
  @moduledoc """
  Projected skeleton for `AshHost.Neural.MlContext`: WebNN context probe admitting NPU and CPU only.
  """

  use Ash.Resource,
    domain: AshHostProjection.Neural,
    authorizers: [AshHost.PolicyAuthorizer]

  @action_ops %{
    probe_context: 0x0001,
  }

  resource do
    description "WebNN context probe admitting NPU and CPU only."
  end

  actions do
    action :probe_context, :map do
      description "Projected capability probe_context (0x0001)."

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

defmodule AshHostProjection.Neural.TensorBuffer do
  @moduledoc """
  Projected skeleton for `AshHost.Neural.TensorBuffer`: Tensor buffer dispatch with GPU interop banned.
  """

  use Ash.Resource,
    domain: AshHostProjection.Neural,
    authorizers: [AshHost.PolicyAuthorizer]

  @action_ops %{
    dispatch_tensor: 0x0505,
  }

  resource do
    description "Tensor buffer dispatch with GPU interop banned."
  end

  actions do
    action :dispatch_tensor, :map do
      description "Projected capability dispatch_tensor (0x0505)."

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

defmodule AshHostProjection.Neural do
  @moduledoc """
  Projected skeleton for `AshHost.Neural`: WebNN contexts (NPU and CPU only), compiled graphs, and tensor buffers.
  """

  use Ash.Domain,
    validate_config_inclusion?: false,
    extensions: [AshHost.DomainExtension]

  domain do
    description "WebNN contexts (NPU and CPU only), compiled graphs, and tensor buffers."
  end

  authorization do
    authorize :always
  end

  resources do
    allow_unregistered? false

    resource AshHostProjection.Neural.CompiledGraph do
      define :inspect_graph
    end

    resource AshHostProjection.Neural.MlContext do
      define :probe_context
    end

    resource AshHostProjection.Neural.TensorBuffer do
      define :dispatch_tensor
    end
  end
end

