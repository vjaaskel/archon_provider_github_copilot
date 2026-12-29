// Command used to start the provider under test. Set PROVIDER_COMMAND to a
// built executable path to run conformance against it instead of `uv run`.
const override = process.env.PROVIDER_COMMAND;

export const PROVIDER_COMMAND: string[] = override
  ? [override]
  : ['uv', 'run', '--no-sync', 'archon-provider-github-copilot'];
