# SPDX-License-Identifier: LicenseRef-P28-SIL-3.0-Universal
# Projected by ggen from ash-host-projection-pack (ontology.ttl). Do not hand-edit.
# Reference (provenance only): /Users/sac/fmam/otp/lib/fmam_otp/ash_host.ex.
# Skeleton law: every action refuses 0xE507 until a real body is authored (no stub returns ok).
# Quarantine law: domain authorizes always, unregistered resources are not allowed, and the
# resource authorizer is the fixed AshHost.PolicyAuthorizer.

defmodule AshHostProjection.Boundary.OpfsLease do
  @moduledoc """
  Projected skeleton for `AshHost.Boundary.OpfsLease`: Jailed OPFS lease validator.
  """

  use Ash.Resource,
    domain: AshHostProjection.Boundary,
    authorizers: [AshHost.PolicyAuthorizer]

  @action_ops %{
    validate_lease: 0x0002,
  }

  resource do
    description "Jailed OPFS lease validator."
  end

  actions do
    action :validate_lease, :map do
      description "Projected capability validate_lease (0x0002)."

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

defmodule AshHostProjection.Boundary.PasskeyAssertion do
  @moduledoc """
  Projected skeleton for `AshHost.Boundary.PasskeyAssertion`: WebAuthn PRF passkey assertion, seat activation, and break-glass verifier.
  """

  use Ash.Resource,
    domain: AshHostProjection.Boundary,
    authorizers: [AshHost.PolicyAuthorizer]

  @action_ops %{
    activate_seat: 0x0502,
    break_glass_assertion: 0x0701,
    verify_assertion: 0x0502,
  }

  resource do
    description "WebAuthn PRF passkey assertion, seat activation, and break-glass verifier."
  end

  actions do
    action :activate_seat, :map do
      description "Projected capability activate_seat (0x0502)."

      run fn _input, _context ->
        {:error, {:refused, 0xE507, :projection_skeleton_not_implemented}}
      end
    end

    action :break_glass_assertion, :map do
      description "Projected capability break_glass_assertion (0x0701)."

      run fn _input, _context ->
        {:error, {:refused, 0xE507, :projection_skeleton_not_implemented}}
      end
    end

    action :verify_assertion, :map do
      description "Projected capability verify_assertion (0x0502)."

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

defmodule AshHostProjection.Boundary.StorageDurability do
  @moduledoc """
  Projected skeleton for `AshHost.Boundary.StorageDurability`: Storage durability state validator.
  """

  use Ash.Resource,
    domain: AshHostProjection.Boundary,
    authorizers: [AshHost.PolicyAuthorizer]

  @action_ops %{
    validate_durability: 0x0603,
  }

  resource do
    description "Storage durability state validator."
  end

  actions do
    action :validate_durability, :map do
      description "Projected capability validate_durability (0x0603)."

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

defmodule AshHostProjection.Boundary.TransportChannel do
  @moduledoc """
  Projected skeleton for `AshHost.Boundary.TransportChannel`: AoQ1 zero-egress transport channel validator.
  """

  use Ash.Resource,
    domain: AshHostProjection.Boundary,
    authorizers: [AshHost.PolicyAuthorizer]

  @action_ops %{
    validate_channel: 0x0601,
  }

  resource do
    description "AoQ1 zero-egress transport channel validator."
  end

  actions do
    action :validate_channel, :map do
      description "Projected capability validate_channel (0x0601)."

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

defmodule AshHostProjection.Boundary.TrustedPolicy do
  @moduledoc """
  Projected skeleton for `AshHost.Boundary.TrustedPolicy`: Trusted Types policy validator.
  """

  use Ash.Resource,
    domain: AshHostProjection.Boundary,
    authorizers: [AshHost.PolicyAuthorizer]

  @action_ops %{
    validate_policy: 0x0701,
  }

  resource do
    description "Trusted Types policy validator."
  end

  actions do
    action :validate_policy, :map do
      description "Projected capability validate_policy (0x0701)."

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

defmodule AshHostProjection.Boundary.WebLock do
  @moduledoc """
  Projected skeleton for `AshHost.Boundary.WebLock`: Web lock validator requiring steal_prohibited true.
  """

  use Ash.Resource,
    domain: AshHostProjection.Boundary,
    authorizers: [AshHost.PolicyAuthorizer]

  @action_ops %{
    validate_lock: 0x0701,
  }

  resource do
    description "Web lock validator requiring steal_prohibited true."
  end

  actions do
    action :validate_lock, :map do
      description "Projected capability validate_lock (0x0701)."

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

defmodule AshHostProjection.Boundary.WebProofAssertion do
  @moduledoc """
  Projected skeleton for `AshHost.Boundary.WebProofAssertion`: Web proof assertion verifier (no NodeShape in ash_host.ttl; present in ash_host.ex).
  """

  use Ash.Resource,
    domain: AshHostProjection.Boundary,
    authorizers: [AshHost.PolicyAuthorizer]

  @action_ops %{
    verify_proof: 0x0504,
  }

  resource do
    description "Web proof assertion verifier (no NodeShape in ash_host.ttl; present in ash_host.ex)."
  end

  actions do
    action :verify_proof, :map do
      description "Projected capability verify_proof (0x0504)."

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

defmodule AshHostProjection.Boundary do
  @moduledoc """
  Projected skeleton for `AshHost.Boundary`: OPFS leases, non-stealable web locks, AoQ1 transport, trusted policy, passkeys, storage durability.
  """

  use Ash.Domain,
    validate_config_inclusion?: false,
    extensions: [AshHost.DomainExtension]

  domain do
    description "OPFS leases, non-stealable web locks, AoQ1 transport, trusted policy, passkeys, storage durability."
  end

  authorization do
    authorize :always
  end

  resources do
    allow_unregistered? false

    resource AshHostProjection.Boundary.OpfsLease do
      define :validate_lease
    end

    resource AshHostProjection.Boundary.PasskeyAssertion do
      define :activate_seat
      define :break_glass_assertion
      define :verify_assertion
    end

    resource AshHostProjection.Boundary.StorageDurability do
      define :validate_durability
    end

    resource AshHostProjection.Boundary.TransportChannel do
      define :validate_channel
    end

    resource AshHostProjection.Boundary.TrustedPolicy do
      define :validate_policy
    end

    resource AshHostProjection.Boundary.WebLock do
      define :validate_lock
    end

    resource AshHostProjection.Boundary.WebProofAssertion do
      define :verify_proof
    end
  end
end

