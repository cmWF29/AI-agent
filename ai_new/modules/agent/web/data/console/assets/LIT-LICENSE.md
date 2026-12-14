# Lit runtime

Hive imports LitElement and html from the single local ES module already shipped
with [Shoelace](https://github.com/shoelace-style/shoelace) in
`shoelace/chunks/chunk.CXZZ2LVK.js`. No CDN, package resolution or second runtime.
Pinned SHA-256 of that module (LF bytes)
`451979923e459a9f79b25f17dbcf8f078b3793dbde6b6950c6a0893e51c956f8`.

The bundled source labels, runtime version markers and license notices identify
these [Lit](https://github.com/lit/lit) packages:

- [lit-element 4.0.2](https://www.npmjs.com/package/lit-element/v/4.0.2)
- [lit-html 3.1.0](https://www.npmjs.com/package/lit-html/v/3.1.0)
- [@lit/reactive-element 2.0.2](https://www.npmjs.com/package/@lit/reactive-element/v/2.0.2)

On a Shoelace update, review the generated exports in `lit.js`, match the
package versions and hash above and rerun the offline console browser tests.
See `shoelace/SHOELACE-LICENSE.md` and `shoelace/ICONS-LICENSE.md` for existing notices.

## BSD 3-Clause License

Copyright 2017 Google LLC
Copyright 2019 Google LLC
Copyright 2022 Google LLC
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice,
   this list of conditions and the following disclaimer.

2. Redistributions in binary form must reproduce the above copyright notice,
   this list of conditions and the following disclaimer in the documentation
   and/or other materials provided with the distribution.

3. Neither the name of the copyright holder nor the names of its contributors
   may be used to endorse or promote products derived from this software
   without specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE
ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE
LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR
CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF
SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS
INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN
CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE)
ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE
POSSIBILITY OF SUCH DAMAGE.
