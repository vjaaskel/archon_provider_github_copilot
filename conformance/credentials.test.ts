import { afterAll, beforeAll, describe, expect, setDefaultTimeout, test } from 'bun:test';
import { connectProvider, type ConnectedProvider } from '@archon/provider-contract/plugin';
import { PROVIDER_COMMAND } from './provider';

// The first request starts a real Copilot runtime, which can exceed Bun's 5 s default.
setDefaultTimeout(30_000);

const CHECK_STATES = ['usable', 'not_connected', 'unusable', 'check_failed'];
const MODEL_STATES = ['models', 'not_connected', 'unsupported', 'failed'];

const proc = Bun.spawn(PROVIDER_COMMAND, {
  cwd: '..',
  stdin: 'pipe',
  stdout: 'pipe',
  stderr: 'inherit',
});

const io = {
  readable: proc.stdout,
  writable: new WritableStream<Uint8Array>({
    write(chunk) {
      proc.stdin.write(chunk);
      proc.stdin.flush();
    },
    close() {
      proc.stdin.end();
    },
  }),
};

let provider: ConnectedProvider;

beforeAll(async () => {
  provider = await connectProvider(io);
});

afterAll(async () => {
  await provider.close();
  expect(await proc.exited).toBe(0);
});

describe('credentials', () => {
  test('declares the static GitHub Copilot credential spec', () => {
    expect(provider.descriptor.credentials).toEqual({
      kind: 'static',
      specs: [
        {
          vendor: 'github-copilot',
          displayName: 'GitHub Copilot',
          kinds: ['subscription', 'ambient'],
          envVars: ['COPILOT_GITHUB_TOKEN', 'GH_TOKEN', 'GITHUB_TOKEN'],
        },
      ],
    });
  });

  test('check_credential returns a contract-valid status', async () => {
    const signal = new AbortController().signal;
    const status = await provider.checkCredential({ env: {}, signal });
    expect(CHECK_STATES).toContain(status.state);
  });

  test('check_credential reports a missing CLI as check_failed', async () => {
    const signal = new AbortController().signal;
    const status = await provider.checkCredential({
      env: {},
      assistantConfig: { cliPath: 'does-not-exist-copilot-cli' },
      signal,
    });
    expect(status.state).toBe('check_failed');
  });

  test('list_models returns a contract-valid catalog', async () => {
    const signal = new AbortController().signal;
    const catalog = await provider.listModels({ scope: 'user', env: {}, signal });
    expect(MODEL_STATES).toContain(catalog.state);
  });
});
