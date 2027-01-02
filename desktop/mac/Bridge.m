#import <Cocoa/Cocoa.h>
#include <sys/stat.h>

// All paths resolve next to this local app. The Wine prefix is never the user's ~/.wine.
static NSString *home, *prefix, *wine, *launcher, *client;
static NSFileManager *fm;
static BOOL exists(NSString *file) {
    struct stat info;
    return lstat(file.fileSystemRepresentation, &info) == 0 && S_ISREG(info.st_mode) && info.st_size > 0;
}
static NSString *join(NSString *left, NSString *right) {
    return [left stringByAppendingPathComponent:right];
}
static BOOL runtimeReady(void) {
    return exists(wine) && [fm isExecutableFileAtPath:wine] &&
        exists(join(wine.stringByDeletingLastPathComponent, @"wineserver"));
}
static BOOL launcherReady(void) {
    for (NSString *name in @[@"jx2game.exe", @"launcher.json", @"runtime/jx2game.exe",
                            @"runtime/jx2game.dll", @"runtime/jx2game.runtimeconfig.json"])
        if (!exists(join(launcher, name))) return NO;
    return YES;
}
static NSString *gameFolder(void) {
    // The supplied updater can normalize gameRoot to its own installation directory.
    for (NSString *root in @[launcher, client]) {
        BOOL present = YES;
        for (NSString *name in @[@"bin/so2game.exe", @"bin/jxbi.exe", @"bin/msvcm80.dll",
                                  @"bin/data/maps.pak", @"bin/data/image.pak", @"bin/data/update_c.pak"])
            if (!exists(join(root, name))) { present = NO; break; }
        if (present) return root;
    }
    return nil;
}
static BOOL clientFound(void) { return gameFolder() != nil; }
static NSString *updateState(void) {
    for (NSString *root in @[launcher, client]) {
        if (exists(join(root, @".jx2launcher/last-update-error.txt")))
            return @"Update មានបញ្ហា។ សូមមើលសារនៅក្នុង JX2 Return និងប្រើ Repair បើចាំបាច់។";
        for (NSString *dir in @[@"bin", @"bin/data"]) {
            for (NSString *file in [fm contentsOfDirectoryAtPath:join(root, dir) error:NULL]) {
                if ([file hasSuffix:@".partial"])
                    return @"Update នៅមិនទាន់ចប់។ សូមមើលភាគរយនៅក្នុង JX2 Return ហើយកុំបើក Launcher ស្ទួន។";
            }
        }
    }
    NSString *installed = gameFolder();
    if (installed && exists(join(installed, @".jx2launcher/install-complete")))
        return @"Update បានចប់។ ចុច បើក Launcher ដើម រួចចុច Play នៅក្នុងផ្ទាំង JX2 Return។";
    if (installed)
        return @"រកឃើញឯកសារ Client។ ពេល Update ចប់ ចុច Play នៅក្នុងផ្ទាំង JX2 Return។";
    return nil;
}
static BOOL localPaths(void) {
    for (NSString *location in @[home, prefix, launcher, client, wine])
        if (![location.stringByResolvingSymlinksInPath isEqual:location.stringByStandardizingPath]) return NO;
    return YES;
}
static void saveResult(NSString *msg) {
    NSString *log = [NSString stringWithFormat:@"%@\n%@\n", [NSDate date],msg];
    [log writeToFile:join(home, @"Mac-check.txt") atomically:YES encoding:NSUTF8StringEncoding error:NULL];
}

// Run a fixed executable with arguments, never a shell command supplied by the user.
// Capture only the bundled system tests. Never log player input or launcher output.
static BOOL run(NSArray<NSString *> *args, NSString *expected, NSString **reason) {
    if (!runtimeReady() || !localPaths()) {
        *reason = @"Missing Wine or unexpected link in the Mac installation.";
        return NO;
    }
    NSTask *task = [NSTask new];
    task.executableURL = [NSURL fileURLWithPath:wine];
    task.arguments = args;
    task.currentDirectoryURL = [NSURL fileURLWithPath:expected ? home : launcher isDirectory:YES];
    NSMutableDictionary *env = [NSMutableDictionary dictionary];
    NSDictionary *parent = NSProcessInfo.processInfo.environment;
    for (NSString *key in @[@"HOME",@"USER",@"LOGNAME",@"LANG",@"LC_CTYPE",@"TMPDIR",@"__CF_USER_TEXT_ENCODING"])
        if (parent[key]) env[key] = parent[key];
    env[@"PATH"] = [wine.stringByDeletingLastPathComponent stringByAppendingString:@":/usr/bin:/bin:/usr/sbin:/sbin"];
    env[@"WINEPREFIX"] = prefix;
    env[@"WINEDEBUG"] = @"-all";
    task.environment = env;
    task.standardInput = NSFileHandle.fileHandleWithNullDevice;
    NSURL *scratch = [NSURL fileURLWithPath:join(home, NSUUID.UUID.UUIDString)];
    NSFileHandle *result = NSFileHandle.fileHandleWithNullDevice;
    if (expected) {
        if (![fm createFileAtPath:scratch.path contents:[NSData data] attributes:@{NSFilePosixPermissions:@0600}]) {
            *reason = @"Cannot write a local test file.";
            return NO;
        }
        result = [NSFileHandle fileHandleForWritingAtPath:scratch.path];
        if (!result) { *reason = @"Cannot record the local test."; return NO; }
    }
    task.standardOutput = result;
    task.standardError = result;
    NSError *error = nil;
    BOOL started = [task launchAndReturnError:&error];
    if (started) {
        if (expected) {
            NSDate *limit = [NSDate dateWithTimeIntervalSinceNow:120];
            while (task.running && limit.timeIntervalSinceNow > 0) [NSThread sleepForTimeInterval:0.1];
            if (task.running) {
                [task terminate];
                *reason = @"Wine did not finish its test in two minutes.";
                started = NO;
            }
        }
        if (started) [task waitUntilExit];
    } else {
        *reason = error.localizedDescription;
    }
    NSString *output = @"";
    if (expected) {
        [result closeFile];
        output = [NSString stringWithContentsOfURL:scratch encoding:NSUTF8StringEncoding error:NULL] ?: @"";
        [fm removeItemAtURL:scratch error:NULL];
    }
    if (!started) return NO;
    if (task.terminationStatus || (expected && ![output containsString:expected])) {
        NSString *brief = [output substringToIndex:MIN(output.length, (NSUInteger)360)];
        *reason = [NSString stringWithFormat:@"Wine exit %d   %@", task.terminationStatus, brief];
        return NO;
    }
    return YES;
}

static BOOL testWine(NSString **reason) {
    if (!run(@[@"--version"], @"wine-", reason)) return NO;
    for (NSString *dir in @[@"system32", @"syswow64"]) {
        NSString *cmd = [NSString stringWithFormat:@"C:\\windows\\%@\\cmd.exe",dir];
        NSString *marker = [@"JX2_CHECK_" stringByAppendingString:dir];
        if (!run(@[cmd, @"/d", @"/c", [@"echo " stringByAppendingString:marker]], marker, reason)) {
            *reason = [NSString stringWithFormat:@"%@   %@", dir, *reason];
            return NO;
        }
        printf("Wine ran %s cmd.exe\n", dir.UTF8String);
    }
    return YES;
}

@interface Controller : NSObject <NSApplicationDelegate, NSWindowDelegate>
@property(strong) NSWindow *window;
@property(strong) NSTextField *status;
@property(strong) NSButton *launch;
@property(strong) NSButton *test;
@property BOOL busy;
@property BOOL checkUI;
@property(copy) NSString *lastState;
@end

@implementation Controller
- (NSTextField *)line:(NSString *)text frame:(NSRect)frame size:(CGFloat)size color:(NSColor *)color {
    NSTextField *field = [NSTextField wrappingLabelWithString:text];
    field.frame = frame;
    field.textColor = color;
    field.font = [NSFont systemFontOfSize:size];
    field.selectable = YES;
    [self.window.contentView addSubview:field];
    return field;
}
- (NSButton *)button:(NSString *)title x:(CGFloat)x width:(CGFloat)width action:(SEL)selector {
    NSButton *button = [NSButton buttonWithTitle:title target:self action:selector];
    button.frame = NSMakeRect(x,23,width,40);
    button.bezelStyle = NSBezelStyleRounded;
    [self.window.contentView addSubview:button];
    return button;
}
- (NSString *)summary {
    if (!runtimeReady()) return @"រកមិនឃើញ Wine ក្នុង JX2-Desktop/Mac/Runtime។";
    if (!launcherReady()) return @"រកមិនឃើញ Launcher ក្នុងថត Windows ឯកជន។";
    if (!localPaths()) return @"សូមពិនិត្យទីតាំងឯកសារ Mac។";
    return updateState() ?:
        @"មានតែ Launcher។ ការដំឡើង Client ដំបូងត្រូវទាញប្រហែល 3.35 GB ពីសេវាដើម។";
}
- (void)refresh:(NSTimer *)timer {
    if (self.busy) return;
    NSString *state = self.summary;
    if (![state isEqualToString:self.lastState]) {
        self.lastState = state;
        self.status.stringValue = state;
    }
    self.launch.enabled = runtimeReady() && launcherReady() && localPaths();
}
- (void)applicationDidFinishLaunching:(NSNotification *)note {
    self.window = [[NSWindow alloc] initWithContentRect:NSMakeRect(0,0,620,396)
         styleMask:NSWindowStyleMaskTitled|NSWindowStyleMaskClosable|NSWindowStyleMaskMiniaturizable
         backing:NSBackingStoreBuffered defer:NO];
    self.window.delegate = self;
    self.window.releasedWhenClosed = NO;
    self.window.appearance = [NSAppearance appearanceNamed:NSAppearanceNameDarkAqua];
    self.window.title = @"JX2 Immortal  ·  Mac";
    self.window.backgroundColor = [NSColor colorWithSRGBRed:0.035 green:0.115 blue:0.13 alpha:1];
    NSColor *gold = [NSColor colorWithSRGBRed:0.95 green:0.8 blue:0.52 alpha:1];
    [self line:@"JX2 IMMORTAL    /    MAC" frame:NSMakeRect(32,337,554,29) size:16 color:gold];
    [self line:@"បើក JX2 Return នៅលើ Mac" frame:NSMakeRect(32,270,556,59) size:27 color:NSColor.whiteColor];
    [self line:@"កម្មវិធីនេះប្រើ Wine ដើម្បីបើក Windows Launcher ដើម។ Update និង Login នៅតែប្រើសេវា JX2 Return។ Game Server ផ្ទាល់ខ្លួនមិនទាន់ដំណើរការទេ។"
          frame:NSMakeRect(32,178,556,85) size:16 color:NSColor.whiteColor];
    self.status = [self line:self.summary frame:NSMakeRect(32,77,556,92) size:15 color:gold];
    self.test = [self button:@"តេស្ត Wine" x:25 width:135 action:@selector(check:)];
    [self button:@"បើកថត Mac" x:165 width:140 action:@selector(reveal:)];
    self.launch = [self button:@"បើក Launcher ដើម" x:365 width:230 action:@selector(play:)];
    self.launch.enabled = runtimeReady() && launcherReady() && localPaths();
    self.test.enabled = runtimeReady();
    self.lastState = self.status.stringValue;
    [NSTimer scheduledTimerWithTimeInterval:5 target:self selector:@selector(refresh:) userInfo:nil repeats:YES];
    [self.window center];
    [self.window makeKeyAndOrderFront:nil];
    [NSApp activateIgnoringOtherApps:YES];
    if (self.checkUI) {
        if (!self.window.visible || !self.test.enabled || self.launch.enabled || !self.status.stringValue.length)
            exit(1);
        puts("Mac window opened. Launch unavailable without a staged launcher.");
        [NSApp terminate:nil];
    }
}
- (void)reveal:(id)sender {
    [NSWorkspace.sharedWorkspace openURL:[NSURL fileURLWithPath:home isDirectory:YES]];
}
- (void)check:(id)sender { [self begin:NO]; }
- (void)play:(id)sender {
    if (self.busy || !launcherReady()) return;
    NSAlert *alert = [NSAlert new];
    alert.messageText = @"បើក JX2 Return ដើម?";
    alert.informativeText = @"Launcher នេះមកពី ZIP ដែលអ្នកបានផ្ដល់ ហើយអាចទាញយក និងបើកកម្មវិធីថ្មីពី JX2 Return។ Wine មិនការពារឯកសារផ្ទាល់ខ្លួនដូចម៉ាស៊ីននិម្មិតទេ។ បន្តតែបើអ្នកទុកចិត្តប្រភពនេះ។";
    [alert addButtonWithTitle:@"បោះបង់"];
    [alert addButtonWithTitle:@"បន្ត"];
    if ([alert runModal] == NSAlertSecondButtonReturn) [self begin:YES];
}
- (void)begin:(BOOL)play {
    if (self.busy) return;
    self.busy = YES;
    self.launch.enabled = self.test.enabled = NO;
    self.status.stringValue = @"កំពុងពិនិត្យ Wine 64-bit និង 32-bit។ លើកដំបូងអាចចំណាយពេលបន្តិច។";
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED,0), ^{
        @autoreleasepool {
            NSString *reason = nil;
            BOOL ok = testWine(&reason);
            NSString *result = ok ? @"Wine 64-bit និង 32-bit ដំណើរការ។" : reason;
            saveResult(result);
            if (ok && play) {
                dispatch_async(dispatch_get_main_queue(), ^{
                    self.status.stringValue = @"កំពុងបើក Launcher ដើម។ បើ Update បានចប់ សូមចុច Play ក្នុងផ្ទាំងហ្គេម។";
                });
                ok = run(@[@"C:\\JX2Immortal\\Launcher\\jx2game.exe"], nil, &reason);
                result = ok ? @"បានផ្ញើសំណើបើក Launcher។ សូមរង់ចាំផ្ទាំង JX2 Return ហើយចុច Play ពេលអាចប្រើបាន។" : reason;
                saveResult(result);
            }
            NSString *message = result;
            dispatch_async(dispatch_get_main_queue(), ^{
                self.busy = NO;
                self.test.enabled = runtimeReady();
                self.launch.enabled = self.test.enabled && launcherReady() && localPaths();
                self.status.stringValue = message;
            });
        }
    });
}
- (BOOL)windowShouldClose:(NSWindow *)sender { return YES; }
- (BOOL)applicationShouldTerminateAfterLastWindowClosed:(NSApplication *)sender { return YES; }
@end

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        umask(0077);
        fm = NSFileManager.defaultManager;
        NSString *base = NSBundle.mainBundle.bundlePath.stringByDeletingLastPathComponent;
        home = join(base, @"JX2-Desktop/Mac");
        wine = join(home, @"Runtime/Wine Devel.app/Contents/Resources/wine/bin/wine");
        prefix = join(home, @"Prefix");
        launcher = join(prefix, @"drive_c/JX2Immortal/Launcher");
        client = join(prefix, @"drive_c/JX2Immortal/Client");
        if (argc == 2 && !strcmp(argv[1],"--check")) {
            printf("Wine %d | Windows launcher %d | client markers %d | local paths %d\n",
                    runtimeReady(), launcherReady(), clientFound(), localPaths());
            return runtimeReady() && launcherReady() && localPaths() ? 0 : 1;
        }
        if (argc == 2 && !strcmp(argv[1],"--self-test")) {
            NSString *reason = nil;
            if (!testWine(&reason)) { fprintf(stderr,"%s\n",reason.UTF8String); return 1; }
            return 0;
        }
        [NSApplication sharedApplication];
        [NSApp setActivationPolicy:NSApplicationActivationPolicyRegular];
        Controller *controller = [Controller new];
        controller.checkUI = argc == 2 && !strcmp(argv[1],"--test-window");
        NSApp.delegate = controller;
        [NSApp run];
    }
    return 0;
}
