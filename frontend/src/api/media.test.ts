import assert from 'node:assert/strict'
import { describe, it } from 'node:test'

import { gradientFor, imageSrcset, imageUrl, textHash } from './media.ts'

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
  it('gives the same name the same colours', () => {
    assert.deepEqual(gradientFor('Chicken Rice'), gradientFor('Chicken Rice'))
  })

  it('gives different names different colours', () => {
    assert.notDeepEqual(gradientFor('Chicken Rice'), gradientFor('Braised Pork Rice'))
  })

  it('hashes the same way every time', () => {
    assert.equal(textHash('OrderUp'), textHash('OrderUp'))
  })

  it('copes with an empty name', () => {
    assert.match(gradientFor('').from, /^hsl\(/)
  })
})
