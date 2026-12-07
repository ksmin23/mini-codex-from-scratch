import {test} from 'node:test';
import {strict as assert} from 'node:assert';
import {newerMcpSelection} from '../src/components/MCP';
test('MCP delayed response and failed save rollback retain newer authoritative selection',()=>{
 const otherWindow={revision:3,ids:[]};const slowResponse={revision:2,ids:['openai_docs']};
 assert.deepEqual(newerMcpSelection(otherWindow,slowResponse),otherWindow);
 assert.deepEqual(newerMcpSelection(slowResponse,otherWindow),otherWindow);
 assert.deepEqual(newerMcpSelection(undefined,slowResponse),slowResponse);
});
