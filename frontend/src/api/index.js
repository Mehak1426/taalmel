import { config } from '../config.js'
import { createApiClient } from './client.js'
import { createMockClient } from './mock.js'

export function createClient() {
  return config.apiMode === 'api' ? createApiClient() : createMockClient()
}
