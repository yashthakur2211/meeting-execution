import AutoScroll from "embla-carousel-auto-scroll"
import { Carousel, CarouselContent, CarouselItem } from "@/components/ui/carousel"

const COMPANIES = [
  { name: "Stripe",     style: "font-bold tracking-tight text-slate-400"              },
  { name: "Vercel",     style: "font-black tracking-tighter text-slate-400"           },
  { name: "Linear",     style: "font-bold tracking-normal text-slate-400"             },
  { name: "Notion",     style: "font-extrabold tracking-tight text-slate-400"         },
  { name: "Figma",      style: "font-bold tracking-wide text-slate-400"               },
  { name: "Atlassian",  style: "font-bold tracking-tight text-slate-400"              },
  { name: "Slack",      style: "font-extrabold tracking-tighter text-slate-400"       },
  { name: "GitHub",     style: "font-black tracking-normal text-slate-400"            },
  { name: "Zapier",     style: "font-bold tracking-tight text-slate-400"              },
  { name: "HubSpot",    style: "font-extrabold tracking-tight text-slate-400"         },
]

// Duplicate for seamless loop
const ITEMS = [...COMPANIES, ...COMPANIES]

interface TrustedByScrollProps {
  heading?: string
}

export function TrustedByScroll({ heading = "Trusted by teams at" }: TrustedByScrollProps) {
  return (
    <section className="pb-16">
      <div className="mx-auto max-w-5xl px-6">
        <div className="rounded-2xl border border-slate-200/80 bg-white/60 backdrop-blur-sm px-8 py-8">
          <p className="mb-7 text-center text-xs font-semibold uppercase tracking-[0.2em] text-slate-400">
            {heading}
          </p>

          {/* Scrolling strip */}
          <div className="relative overflow-hidden">
            {/* Fade masks on edges */}
            <div className="pointer-events-none absolute inset-y-0 left-0 z-10 w-16"
              style={{ background: 'linear-gradient(to right, rgba(255,255,255,0.85), transparent)' }} />
            <div className="pointer-events-none absolute inset-y-0 right-0 z-10 w-16"
              style={{ background: 'linear-gradient(to left, rgba(255,255,255,0.85), transparent)' }} />

            <Carousel
              opts={{ loop: true, dragFree: true }}
              plugins={[AutoScroll({ playOnInit: true, speed: 1, stopOnInteraction: false, stopOnMouseEnter: true })]}
            >
              <CarouselContent className="ml-0">
                {ITEMS.map((co, i) => (
                  <CarouselItem
                    key={`${co.name}-${i}`}
                    className="flex basis-1/3 justify-center pl-0 sm:basis-1/4 md:basis-1/5 lg:basis-1/6"
                  >
                    <div className="mx-6 flex shrink-0 items-center justify-center py-2">
                      <span className={`text-base select-none transition-colors hover:text-slate-600 ${co.style}`}>
                        {co.name}
                      </span>
                    </div>
                  </CarouselItem>
                ))}
              </CarouselContent>
            </Carousel>
          </div>
        </div>
      </div>
    </section>
  )
}
