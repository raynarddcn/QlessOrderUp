import assert from 'node:assert/strict'
import { describe, it } from 'node:test'

import { GRADIENTS, gradientFor, imageSrcset, imageUrl, textHash } from './media.ts'

describe('the image URL convention', () => {
  it('builds the two sizes of a stored picture', () => {
    assert.equal(imageUrl('/media/menu-items/abc123', 320), '/media/menu-items/abc123-320.jpg')
    assert.equal(imageUrl('/media/menu-items/abc123', 960), '/media/menu-items/abc123-960.jpg')
  })

  it('leaves an external URL alone', () => {
    assert.equal(imageUrl('https://example.com/p.jpg', 320), 'https://example.com/p.jpg')
  })

  it('has nothing to build without a picture', () => {
    assert.equal(imageUrl(null, 320), '')
    assert.equal(imageUrl(undefined, 960), '')
    assert.equal(imageSrcset(null), undefined)
  })

  it('builds a srcset for a stored picture', () => {
    assert.equal(
      imageSrcset('/media/menu-items/abc123'),
      '/media/menu-items/abc123-320.jpg 320w, /media/menu-items/abc123-960.jpg 960w',
    )
  })
})

describe('the placeholder gradient', () => {
  it('picks the colour by the id, so a rename does not change it', () => {
    assert.deepEqual(gradientFor(7), gradientFor(7))
    assert.notDeepEqual(gradientFor(7), gradientFor(8))
  })

  it('wraps around the six gradients', () => {
    assert.deepEqual(gradientFor(0), gradientFor(GRADIENTS.length))
    assert.deepEqual(gradientFor(1), gradientFor(GRADIENTS.length + 1))
  })

  it('falls back to the name when there is no id', () => {
    assert.deepEqual(gradientFor(null, 'Chicken Rice'), gradientFor(null, 'Chicken Rice'))
    assert.notDeepEqual(gradientFor(null, 'Chicken Rice'), gradientFor(null, 'Braised Pork Rice'))
  })

  it('always picks one of the six', () => {
    for (let id = 0; id < 20; id += 1) {
      assert.ok(GRADIENTS.includes(gradientFor(id)))
    }
  })

  it('hashes the same way every time', () => {
    assert.equal(textHash('OrderUp'), textHash('OrderUp'))
  })
})
