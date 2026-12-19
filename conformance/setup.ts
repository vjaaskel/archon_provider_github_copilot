// @archon/provider-contract is not published to npm, so check out the pinned
// release tag (see ../contract/PIN.md) and install the package from that checkout.
import { existsSync } from 'node:fs';

const TAG = 'v0.20.2';
const target = '.archon';

if (!existsSync(target)) {
  const result = Bun.spawnSync(
    [
      'git',
      'clone',
      '--depth',
      '1',
      '--branch',
      TAG,
      'https://github.com/coleam00/Archon.git',
      target,
    ],
    { stdout: 'inherit', stderr: 'inherit' }
  );
  if (result.exitCode !== 0) process.exit(result.exitCode);
}
