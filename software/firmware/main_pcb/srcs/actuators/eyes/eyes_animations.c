#include "eyes_animations.h"
#include "utils.h"

// keyframe_t = { duration_ms, intensity (bits 7-4 = left eye, 3-0 = right eye, 0-15 each), &frame }

// happy: 48 keyframes, 4 frames, 13780 ms
static const eyes_frame_t eyesFrameshappy[4] PROGMEM = {
  { // 0
    { // left
      0b00000000,
      0b00000000,
      0b01000100,
      0b01000100,
      0b00111000,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b01000100,
      0b01000100,
      0b00111000,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 1
    { // left
      0b00000000,
      0b00000000,
      0b00100010,
      0b00100010,
      0b00011100,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00100010,
      0b00100010,
      0b00011100,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 2
    { // left
      0b00000000,
      0b00000000,
      0b00100010,
      0b00011100,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00100010,
      0b00011100,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 3
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    }
  }
};

static const keyframe_t eyesAnimationhappy[] PROGMEM = {
  { 4000, 0x33, &eyesFrameshappy[0] },
  { 500, 0x99, &eyesFrameshappy[0] },
  { 500, 0x33, &eyesFrameshappy[0] },
  { 500, 0xAA, &eyesFrameshappy[0] },
  { 100, 0x1F, &eyesFrameshappy[1] },
  { 100, 0x1F, &eyesFrameshappy[1] },
  { 100, 0x2E, &eyesFrameshappy[1] },
  { 100, 0x5B, &eyesFrameshappy[1] },
  { 100, 0x97, &eyesFrameshappy[1] },
  { 100, 0xD3, &eyesFrameshappy[1] },
  { 100, 0xF1, &eyesFrameshappy[1] },
  { 100, 0xF1, &eyesFrameshappy[1] },
  { 100, 0xD3, &eyesFrameshappy[1] },
  { 100, 0x97, &eyesFrameshappy[1] },
  { 100, 0x5B, &eyesFrameshappy[1] },
  { 100, 0x2E, &eyesFrameshappy[1] },
  { 100, 0x1F, &eyesFrameshappy[1] },
  { 100, 0x1F, &eyesFrameshappy[1] },
  { 100, 0x1F, &eyesFrameshappy[1] },
  { 100, 0x2E, &eyesFrameshappy[1] },
  { 100, 0x5B, &eyesFrameshappy[1] },
  { 100, 0x97, &eyesFrameshappy[1] },
  { 100, 0xD3, &eyesFrameshappy[1] },
  { 100, 0xF1, &eyesFrameshappy[1] },
  { 100, 0xF1, &eyesFrameshappy[1] },
  { 100, 0xD3, &eyesFrameshappy[1] },
  { 100, 0x97, &eyesFrameshappy[1] },
  { 100, 0x5B, &eyesFrameshappy[1] },
  { 100, 0x2E, &eyesFrameshappy[1] },
  { 100, 0x1F, &eyesFrameshappy[1] },
  { 100, 0x1F, &eyesFrameshappy[1] },
  { 100, 0x1F, &eyesFrameshappy[1] },
  { 100, 0x2E, &eyesFrameshappy[1] },
  { 100, 0x5B, &eyesFrameshappy[1] },
  { 100, 0x97, &eyesFrameshappy[1] },
  { 100, 0xD3, &eyesFrameshappy[1] },
  { 100, 0xF1, &eyesFrameshappy[1] },
  { 100, 0xF1, &eyesFrameshappy[1] },
  { 100, 0xD3, &eyesFrameshappy[1] },
  { 100, 0x97, &eyesFrameshappy[1] },
  { 100, 0x5B, &eyesFrameshappy[1] },
  { 100, 0x2E, &eyesFrameshappy[1] },
  { 100, 0x1F, &eyesFrameshappy[1] },
  { 100, 0x1F, &eyesFrameshappy[1] },
  { 80, 0x33, &eyesFrameshappy[2] },
  { 100, 0x55, &eyesFrameshappy[3] },
  { 100, 0x44, &eyesFrameshappy[2] },
  { 4000, 0x33, &eyesFrameshappy[1] }
};

// Idle: 21 keyframes, 11 frames, 15200 ms
static const eyes_frame_t eyesFramesIdle[11] PROGMEM = {
  { // 0
    { // left
      0b00000000,
      0b00111100,
      0b01000010,
      0b01000010,
      0b01000010,
      0b00111100,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00111100,
      0b01000010,
      0b01000010,
      0b01000010,
      0b00111100,
      0b00000000,
      0b00000000
    }
  },
  { // 1
    { // left
      0b00000000,
      0b00111100,
      0b01000010,
      0b01000010,
      0b01000010,
      0b01000010,
      0b00111100,
      0b00000000
    },
    { // right
      0b00000000,
      0b00111100,
      0b01000010,
      0b01000010,
      0b01000010,
      0b01000010,
      0b00111100,
      0b00000000
    }
  },
  { // 2
    { // left
      0b11111111,
      0b11111111,
      0b11111111,
      0b11111101,
      0b11111001,
      0b11110001,
      0b11100011,
      0b11111111
    },
    { // right
      0b11111111,
      0b11111111,
      0b11111111,
      0b10111111,
      0b10011111,
      0b10001111,
      0b11000111,
      0b11111111
    }
  },
  { // 3
    { // left
      0b11111111,
      0b11111111,
      0b11111111,
      0b11111111,
      0b10001111,
      0b10001111,
      0b10011111,
      0b11111111
    },
    { // right
      0b11111111,
      0b11111111,
      0b11111111,
      0b11111111,
      0b10001111,
      0b10001111,
      0b10011111,
      0b11111111
    }
  },
  { // 4
    { // left
      0b00000000,
      0b00000000,
      0b01111000,
      0b01111000,
      0b01100000,
      0b01100000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b01111000,
      0b01111000,
      0b01100000,
      0b01100000,
      0b00000000,
      0b00000000
    }
  },
  { // 5
    { // left
      0b00000000,
      0b00000000,
      0b00001110,
      0b00001110,
      0b00000110,
      0b00000110,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00001110,
      0b00001110,
      0b00000110,
      0b00000110,
      0b00000000,
      0b00000000
    }
  },
  { // 6
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01100000,
      0b01100000,
      0b01000000,
      0b01110000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01100000,
      0b01100000,
      0b01000000,
      0b01110000,
      0b00000000
    }
  },
  { // 7
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01100000,
      0b01100000,
      0b01111000,
      0b01111000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01100000,
      0b01100000,
      0b01111000,
      0b01111000,
      0b00000000
    }
  },
  { // 8
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000110,
      0b00000110,
      0b00001110,
      0b00001110,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000110,
      0b00000110,
      0b00001110,
      0b00001110,
      0b00000000
    }
  },
  { // 9
    { // left
      0b00000111,
      0b00000111,
      0b00000011,
      0b00000011,
      0b00000011,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000111,
      0b00000111,
      0b00000011,
      0b00000011,
      0b00000011,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 10
    { // left
      0b00000000,
      0b01110000,
      0b01000000,
      0b01000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b01110000,
      0b01000000,
      0b01000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    }
  }
};

static const keyframe_t eyesAnimationIdle[] PROGMEM = {
  { 200, 0xFF, &eyesFramesIdle[0] },
  { 200, 0xFF, &eyesFramesIdle[1] },
  { 200, 0xFF, &eyesFramesIdle[0] },
  { 200, 0xFF, &eyesFramesIdle[1] },
  { 200, 0xFF, &eyesFramesIdle[0] },
  { 200, 0xFF, &eyesFramesIdle[0] },
  { 200, 0xFF, &eyesFramesIdle[1] },
  { 200, 0xFF, &eyesFramesIdle[0] },
  { 200, 0xFF, &eyesFramesIdle[1] },
  { 200, 0xFF, &eyesFramesIdle[0] },
  { 200, 0xFF, &eyesFramesIdle[1] },
  { 4000, 0xFF, &eyesFramesIdle[1] },
  { 1000, 0xFF, &eyesFramesIdle[2] },
  { 1000, 0xFF, &eyesFramesIdle[3] },
  { 1000, 0xFF, &eyesFramesIdle[4] },
  { 1000, 0xFF, &eyesFramesIdle[5] },
  { 1000, 0xFF, &eyesFramesIdle[6] },
  { 1000, 0xFF, &eyesFramesIdle[7] },
  { 1000, 0xFF, &eyesFramesIdle[8] },
  { 1000, 0xFF, &eyesFramesIdle[9] },
  { 1000, 0xFF, &eyesFramesIdle[10] }
};

const animation_t eyeAnimationMap[EYES_ANIMATION_COUNT] = {
  [EYES_ANIMATION_HAPPY] = { eyesAnimationhappy, ARRAY_SIZE(eyesAnimationhappy), 1 },
  [EYES_ANIMATION_IDLE] = { eyesAnimationIdle, ARRAY_SIZE(eyesAnimationIdle), 1 }
};
