import assert from 'node:assert/strict'
import {height} from '../web/walk.js'
const z = [[0, 4], [2, 1]]
assert.equal(height(z, .5, .5), 3)
assert.equal(height(z, .75, .75), 2)
assert.equal(height(z, -1, 50), 2)
