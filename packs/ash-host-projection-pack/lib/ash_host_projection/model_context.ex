# SPDX-License-Identifier: LicenseRef-P28-SIL-3.0-Universal
# Projected by ggen from ash-host-projection-pack (ontology.ttl). Do not hand-edit.
# Reference (provenance only): /Users/sac/fmam/otp/lib/fmam_otp/ash_host.ex.
# Skeleton law: every action refuses 0xE507 until a real body is authored (no stub returns ok).
# Quarantine law: domain authorizes always, unregistered resources are not allowed, and the
# resource authorizer is the fixed AshHost.PolicyAuthorizer.

defmodule AshHostProjection.ModelContext.DeclarativeForm do
  @moduledoc """
  Projected skeleton for `AshHost.ModelContext.DeclarativeForm`: Declarative form validator requiring toolautosubmit false.
  """

  use Ash.Resource,
    domain: AshHostProjection.ModelContext,
    authorizers: [AshHost.PolicyAuthorizer]

  @action_ops %{
    validate_form: 0x0408,
  }

  resource do
    description "Declarative form validator requiring toolautosubmit false."
  end

  actions do
    action :validate_form, :map do
      description "Projected capability validate_form (0x0408)."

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

defmodule AshHostProjection.ModelContext.ModelContextTool do
  @moduledoc """
  Projected skeleton for `AshHost.ModelContext.ModelContextTool`: document.modelContext tool registration inspector.
  """

  use Ash.Resource,
    domain: AshHostProjection.ModelContext,
    authorizers: [AshHost.PolicyAuthorizer]

  @action_ops %{
    inspect_tool: 0x0002,
  }

  resource do
    description "document.modelContext tool registration inspector."
  end

  actions do
    action :inspect_tool, :map do
      description "Projected capability inspect_tool (0x0002)."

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

defmodule AshHostProjection.ModelContext.ToolInvocation do
  @moduledoc """
  Projected skeleton for `AshHost.ModelContext.ToolInvocation`: Tool invocation dispatch requiring FLAG_SHACL_RECEIPTED.
  """

  use Ash.Resource,
    domain: AshHostProjection.ModelContext,
    authorizers: [AshHost.PolicyAuthorizer]

  @action_ops %{
    dispatch_invocation: 0x0003,
  }

  resource do
    description "Tool invocation dispatch requiring FLAG_SHACL_RECEIPTED."
  end

  actions do
    action :dispatch_invocation, :map do
      description "Projected capability dispatch_invocation (0x0003)."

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

defmodule AshHostProjection.ModelContext do
  @moduledoc """
  Projected skeleton for `AshHost.ModelContext`: document.modelContext tools, declarative forms, and receipted tool invocations.
  """

  use Ash.Domain,
    validate_config_inclusion?: false,
    extensions: [AshHost.DomainExtension]

  domain do
    description "document.modelContext tools, declarative forms, and receipted tool invocations."
  end

  authorization do
    authorize :always
  end

  resources do
    allow_unregistered? false

    resource AshHostProjection.ModelContext.DeclarativeForm do
      define :validate_form
    end

    resource AshHostProjection.ModelContext.ModelContextTool do
      define :inspect_tool
    end

    resource AshHostProjection.ModelContext.ToolInvocation do
      define :dispatch_invocation
    end
  end
end

