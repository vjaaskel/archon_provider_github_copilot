import { afterAll, beforeAll, describe, expect, setDefaultTimeout, test } from 'bun:test';
import { connectProvider, type ConnectedProvider } from '@archon/provider-contract/plugin';
import { PROVIDER_COMMAND } from './provider';

// A real model turn can take well over Bun's 5 s default.
setDefaultTimeout(120_000);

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

type Result = {
  type: 'result';
  isError?: boolean;
  failure?: { class: string; evidence: string };
  structuredOutput?: unknown;
  tokens?: unknown;
  tokensUnknown?: boolean;
};

async function runTurn(prompt: string, schema: Record<string, unknown>): Promise<Result> {
  const results: Result[] = [];
  const stream = provider.sendQuery(prompt, process.cwd(), undefined, {
    outputFormat: { type: 'json_schema', schema },
  });
  for await (const chunk of stream) {
    if (chunk.type === 'result') results.push(chunk as unknown as Result);
  }
  expect(results).toHaveLength(1);
  return results[0];
}

describe('structured output', () => {
  test('declares best-effort structured output without correction', () => {
    const capabilities = provider.descriptor.capabilities;
    expect(capabilities.structuredOutput).toBe('best-effort');
    expect(capabilities.structuredOutputCorrection).toBeUndefined();
  });

  test('an invalid schema is a schema_unmet failure without a model call', async () => {
    const result = await runTurn('Reply with {"a":1}.', { type: 'nonsense' });
    expect(result.isError).toBe(true);
    expect(result.failure).toEqual({
      class: 'schema_unmet',
      evidence: 'schema_unmet;reason=schema_invalid',
    });
    expect(result.structuredOutput).toBeUndefined();
    expect(result.tokensUnknown).toBe(true);
  });

  test('a conforming response returns the parsed object', async () => {
    const schema = {
      type: 'object',
      properties: { answer: { type: 'integer' } },
      required: ['answer'],
      additionalProperties: false,
    };
    const result = await runTurn('What is 6 times 7? Answer using the required format.', schema);
    if (result.isError) {
      // Without a usable Copilot login the turn fails for a reason unrelated to this feature.
      expect(result.failure?.class).not.toBe('schema_unmet');
      return;
    }
    expect(result.structuredOutput).toEqual({ answer: 42 });
  });
});
