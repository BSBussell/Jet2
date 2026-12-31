#import <UIKit/UIKit.h>
#include <SDL3/SDL.h>
#include <cmath>
#include <algorithm>
#include <cstdint>

extern "C" void HostIosTouch(uint32_t buttons, int lx, int ly, int rx, int ry, bool shown);
extern "C" bool HostIosMenu();

namespace {
struct Button { int id; const char * label; float x, y, r; bool menu; };
const Button buttons[] = {
    {0,"A",-.17f,.80f,.095f,false}, {1,"B",-.115f,.575f,.075f,false},
    {2,"X",-.40f,.86f,.075f,false}, {3,"Y",-.345f,.635f,.075f,false},
    {7,"SPRAY",-.33f,.42f,.075f,false}, {10,"SHUFFLE",-.56f,.70f,.075f,false},
    {6,"CAM",-.115f,.425f,.055f,false}, {9,"START",.08f,.07f,.043f,false},
    {16,"CHAT",.195f,.07f,.043f,false}, {11,"SONG",.31f,.07f,.043f,false}, {5,"HUD",.425f,.07f,.043f,false},
    {4,"FLY",.54f,.07f,.043f,false}, {17,"JOIN",.655f,.07f,.043f,false},
    {12,"▲",.16f,.19f,.055f,true}, {13,"▼",.16f,.39f,.055f,true},
    {14,"◀",.065f,.29f,.055f,true}, {15,"▶",.255f,.29f,.055f,true}
};
enum { Move = -1, Look = -2, Empty = -3 };
struct Finger {
    __unsafe_unretained UITouch * touch = nil;
    int action = Empty;
    CGPoint start{}, point{};
};
void PressKey(SDL_Scancode scan, SDL_Keycode key) {
    SDL_Event event{};
    event.type = SDL_EVENT_KEY_DOWN;
    event.key.scancode = scan;
    event.key.key = key;
    event.key.down = true;
    SDL_PushEvent(&event);
    event.type = SDL_EVENT_KEY_UP;
    event.key.down = false;
    SDL_PushEvent(&event);
}
}

@interface JetTouchView : UIView {
    Finger fingers[12];
    BOOL menu;
    NSTimer * watch;
}
@end

@implementation JetTouchView
- (CGPoint)centerFor:(const Button &)b {
    CGFloat h = self.bounds.size.height;
    return CGPointMake(b.x * h + (b.x < 0 ? self.bounds.size.width : 0), b.y * h);
}
- (int)buttonAt:(CGPoint)p {
    CGFloat h = self.bounds.size.height;
    for (const Button &b : buttons) {
        if (b.menu && !menu) continue;
        CGPoint c = [self centerFor:b];
        if (hypot(p.x-c.x, p.y-c.y) < b.r*h*1.15) return b.id;
    }
    return p.x < self.bounds.size.width/2 ? Move : Look;
}
- (void)send {
    uint32_t bits = 0;
    int axes[4] = {};
    CGFloat reach = std::max((CGFloat)1, self.bounds.size.height * .16);
    for (const Finger &f : fingers) {
        if (!f.touch) continue;
        if (f.action >= 0 && f.action < 16) bits |= 1u << f.action;
        else if (f.action == Move || f.action == Look) {
            double x = (f.point.x-f.start.x)/reach, y = (f.start.y-f.point.y)/reach;
            double length = std::max(1.0, hypot(x,y));
            int i = f.action == Move ? 0 : 2;
            axes[i] = (int)(32767*x/length);
            axes[i+1] = (int)(32767*y/length);
        }
    }
    HostIosTouch(bits, axes[0], axes[1], axes[2], axes[3], true);
    [self setNeedsDisplay];
}
- (void)clearTouches {
    for (Finger &f : fingers) f = Finger{};
    [self send];
}
- (void)checkMenu:(NSTimer *)timer {
    if (menu != HostIosMenu()) {
        menu = HostIosMenu();
        [self clearTouches];
    }
}
- (instancetype)initWithFrame:(CGRect)frame {
    if ((self = [super initWithFrame:frame])) {
        self.backgroundColor = UIColor.clearColor;
        self.opaque = NO;
        self.multipleTouchEnabled = YES;
        menu = HostIosMenu();
        watch = [NSTimer scheduledTimerWithTimeInterval:.25 target:self selector:@selector(checkMenu:) userInfo:nil repeats:YES];
        [NSNotificationCenter.defaultCenter addObserver:self selector:@selector(clearTouches) name:UIApplicationWillResignActiveNotification object:nil];
        [self send];
    }
    return self;
}
- (void)touchesBegan:(NSSet<UITouch *> *)touches withEvent:(UIEvent *)event {
    for (UITouch *t in touches) {
        for (Finger &f : fingers) {
            if (f.touch) continue;
            CGPoint p = [t locationInView:self];
            int action = [self buttonAt:p];
            if (action < 0) {
                for (const Finger &other : fingers)
                    if (other.touch && other.action == action) { action = Empty; break; }
            }
            f = {t, action, p, p};
            if (action == 16) PressKey(SDL_SCANCODE_T, SDLK_T);
            if (action == 17) PressKey(SDL_SCANCODE_J, SDLK_J);
            break;
        }
    }
    [self send];
}
- (void)touchesMoved:(NSSet<UITouch *> *)touches withEvent:(UIEvent *)event {
    for (UITouch *t in touches) for (Finger &f : fingers) if (f.touch == t) {
        f.point = [t locationInView:self];
        if (f.action >= 0) {
            int next = [self buttonAt:f.point];
            if (next >= 0) f.action = next;
        }
    }
    [self send];
}
- (void)touchesEnded:(NSSet<UITouch *> *)touches withEvent:(UIEvent *)event {
    for (UITouch *t in touches) for (Finger &f : fingers) if (f.touch == t) f = Finger{};
    [self send];
}
- (void)touchesCancelled:(NSSet<UITouch *> *)touches withEvent:(UIEvent *)event {
    [self touchesEnded:touches withEvent:event];
}
- (void)drawRect:(CGRect)rect {
    CGFloat h = self.bounds.size.height;
    CGContextRef ctx = UIGraphicsGetCurrentContext();
    uint32_t active = 0;
    for (const Finger &f : fingers) if (f.touch && f.action >= 0) active |= 1u << f.action;
    for (const Button &b : buttons) {
        if (b.menu && !menu) continue;
        CGPoint c = [self centerFor:b];
        CGFloat r = b.r*h;
        BOOL down = (active & (1u << b.id)) != 0;
        CGContextSetFillColorWithColor(ctx, [UIColor colorWithWhite:down ? .9 : .08 alpha:down ? .65 : .36].CGColor);
        CGContextSetStrokeColorWithColor(ctx, [UIColor colorWithWhite:1 alpha:.55].CGColor);
        CGContextSetLineWidth(ctx, 1.5);
        CGRect circle = CGRectMake(c.x-r,c.y-r,2*r,2*r);
        CGContextFillEllipseInRect(ctx,circle);
        CGContextStrokeEllipseInRect(ctx,circle);
        NSString *label = @(b.label);
        NSDictionary *attrs = @{NSFontAttributeName:[UIFont boldSystemFontOfSize:std::max((CGFloat)9, r*.45)],
                                NSForegroundColorAttributeName:UIColor.whiteColor};
        CGSize size = [label sizeWithAttributes:attrs];
        [label drawAtPoint:CGPointMake(c.x-size.width/2,c.y-size.height/2) withAttributes:attrs];
    }
    for (const Finger &f : fingers) if (f.touch && (f.action == Move || f.action == Look)) {
        CGFloat r = h*.16;
        CGContextSetStrokeColorWithColor(ctx, [UIColor colorWithWhite:1 alpha:.5].CGColor);
        CGContextStrokeEllipseInRect(ctx, CGRectMake(f.start.x-r,f.start.y-r,2*r,2*r));
        CGContextSetFillColorWithColor(ctx, [UIColor colorWithWhite:1 alpha:.5].CGColor);
        CGContextFillEllipseInRect(ctx, CGRectMake(f.point.x-r/3,f.point.y-r/3,2*r/3,2*r/3));
    }
}
@end

void HostIosAttachTouch(SDL_Window *window) {
    void *ptr = SDL_GetPointerProperty(SDL_GetWindowProperties(window), SDL_PROP_WINDOW_UIKIT_WINDOW_POINTER, nullptr);
    if (!ptr) return;
    UIWindow *ui = (__bridge UIWindow *)ptr;
    dispatch_async(dispatch_get_main_queue(), ^{
        for (UIView *v in ui.subviews) if ([v isKindOfClass:JetTouchView.class]) return;
        JetTouchView *view = [[JetTouchView alloc] initWithFrame:ui.bounds];
        view.autoresizingMask = UIViewAutoresizingFlexibleWidth | UIViewAutoresizingFlexibleHeight;
        [ui addSubview:view];
    });
}
