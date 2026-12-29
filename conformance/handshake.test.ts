import { afterAll, beforeAll, describe, expect, test } from 'bun:test';
import { connectProvider, type ConnectedProvider } from '@archon/provider-contract/plugin';
import { PROVIDER_COMMAND } from './provider';

// Provider id under test; a single constant in case Archon rejects it.
const PROVIDER_ID = 'github-copilot';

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

describe('handshake', () => {
  test('advertises the github-copilot descriptor', () => {
    expect(provider.descriptor.id).toBe(PROVIDER_ID);
    expect(provider.descriptor.displayName).toBe('GitHub Copilot');
  });

  test('declares only honest capabilities', () => {
    const { capabilities } = provider.descriptor;
    expect(capabilities.mcp).toBe(false);
    expect(capabilities.hooks).toBe(false);
    expect(capabilities.skills).toBe(false);
    expect(capabilities.costControl).toBe(false);
    expect(capabilities.structuredOutput).not.toBe('enforced');
  });
});
