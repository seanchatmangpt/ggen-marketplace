# SPDX-License-Identifier: LicenseRef-P28-SIL-3.0-Universal
# Projected by ggen from ash-host-projection-pack (ontology.ttl). Do not hand-edit.
# Reference (provenance only): /Users/sac/fmam/otp/lib/fmam_otp/ash_host.ex.
# Skeleton law: every action refuses 0xE507 until a real body is authored (no stub returns ok).
# Quarantine law: domain authorizes always, unregistered resources are not allowed, and the
# resource authorizer is the fixed AshHost.PolicyAuthorizer.

defmodule AshHostProjection.Capability.ApiProbe do
  @moduledoc """
  Projected skeleton for `AshHost.Capability.ApiProbe`: Read-only host API probe refusing banned WebGPU and missing APIs.
  """

  use Ash.Resource,
    domain: AshHostProjection.Capability,
    authorizers: [AshHost.PolicyAuthorizer]

  @action_ops %{
    probe_api: 0x0002,
  }

  resource do
    description "Read-only host API probe refusing banned WebGPU and missing APIs."
  end

  actions do
    action :probe_api, :map do
      description "Projected capability probe_api (0x0002)."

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

defmodule AshHostProjection.Capability.PermissionGrant do
  @moduledoc """
  Projected skeleton for `AshHost.Capability.PermissionGrant`: Read-only permission grant evaluator.
  """

  use Ash.Resource,
    domain: AshHostProjection.Capability,
    authorizers: [AshHost.PolicyAuthorizer]

  @action_ops %{
    evaluate_grant: 0x0701,
  }

  resource do
    description "Read-only permission grant evaluator."
  end

  actions do
    action :evaluate_grant, :map do
      description "Projected capability evaluate_grant (0x0701)."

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

defmodule AshHostProjection.Capability.RuntimeProfile do
  @moduledoc """
  Projected skeleton for `AshHost.Capability.RuntimeProfile`: Read-only host runtime and crossOriginIsolated profile inspector.
  """

  use Ash.Resource,
    domain: AshHostProjection.Capability,
    authorizers: [AshHost.PolicyAuthorizer]

  @action_ops %{
    inspect_profile: 0x0001,
  }

  resource do
    description "Read-only host runtime and crossOriginIsolated profile inspector."
  end

  actions do
    action :inspect_profile, :map do
      description "Projected capability inspect_profile (0x0001)."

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

defmodule AshHostProjection.Capability do
  @moduledoc """
  Projected skeleton for `AshHost.Capability`: Runtime profile inspection, host API probes, and permission grant evaluation.
  """

  use Ash.Domain,
    validate_config_inclusion?: false,
    extensions: [AshHost.DomainExtension]

  domain do
    description "Runtime profile inspection, host API probes, and permission grant evaluation."
  end

  authorization do
    authorize :always
  end

  resources do
    allow_unregistered? false

    resource AshHostProjection.Capability.ApiProbe do
      define :probe_api
    end

    resource AshHostProjection.Capability.PermissionGrant do
      define :evaluate_grant
    end

    resource AshHostProjection.Capability.RuntimeProfile do
      define :inspect_profile
    end
  end
end

